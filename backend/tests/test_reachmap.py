"""End-to-end backend, security, session-isolation, SSRF, and grounding tests for ReachMap."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
import time

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import ROOT_DIR, SAMPLE_PROFILES_PATH, Settings  # noqa: E402
from app.cv_parser import parse_profile_facts  # noqa: E402
from app.email_finder import generate_email_candidates, verify_email_pattern  # noqa: E402
from app.email_generator import verify_draft_grounding  # noqa: E402
from app.factory import create_app  # noqa: E402
from app.matcher import HybridStartupMatcher  # noqa: E402
from app.schemas import EmailDraft, GroundingReport, StartupRecord, FounderInfo, UserProfile  # noqa: E402
from app.sender import send_via_smtp_self, validate_safe_test_recipient  # noqa: E402
from conftest import register_cleanup  # noqa: E402

try:
    import tqdm

    tqdm.tqdm.monitor_interval = 0
except Exception:
    pass

SESSION_A = "test_session_alpha_1234567890"
SESSION_B = "test_session_bravo_0987654321"


class ASGIClient:
    """Sync ASGI client backed by a single reusable asyncio.Runner + httpx.ASGITransport."""

    def __init__(self, app, headers: dict[str, str] | None = None) -> None:
        self.app = app
        self.headers = headers or {}
        self._runner = asyncio.Runner()
        self._closed = False
        register_cleanup(self.close)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._runner.close()
        except Exception:
            pass
        for t in list(threading.enumerate()):
            if t is not threading.main_thread() and not t.daemon and "AnyIO" in t.name:
                t.join(timeout=1.0)

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _send() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app, client=("198.51.100.1", 12345)),
                base_url="http://testserver",
                headers=self.headers,
            ) as client:
                return await client.request(method, url, **kwargs)

        return self._runner.run(_send())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs) -> httpx.Response:
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs) -> httpx.Response:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)


def _make_settings(
    tmp_path: Path,
    *,
    public_demo_mode: bool = False,
    allow_smtp_self: bool = False,
    embedding_mode: str = "tfidf",
    max_pdf_bytes: int = 10 * 1024 * 1024,
    rate_limit_max_requests: int = 100,
    test_recipient_allowlist: tuple[str, ...] = (),
    smtp_host: str = "",
    smtp_user: str = "",
    smtp_password: str = "",
) -> Settings:
    return Settings(
        db_path=tmp_path / "test_reachmap.db",
        ollama_base_url="http://127.0.0.1:19999",
        ollama_model="mistral:latest",
        smtp_host=smtp_host,
        smtp_port=587,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        test_recipient_allowlist=test_recipient_allowlist,
        public_demo_mode=public_demo_mode,
        allow_smtp_self=allow_smtp_self,
        embedding_mode=embedding_mode,
        max_pdf_bytes=max_pdf_bytes,
        profile_ttl_hours=24,
        rate_limit_window_sec=60,
        rate_limit_max_requests=rate_limit_max_requests,
    )


def _make_client(tmp_path: Path, session_id: str = SESSION_A, **kwargs) -> ASGIClient:
    cfg = _make_settings(tmp_path, **kwargs)
    headers = {"X-ReachMap-Session": session_id} if session_id else {}
    return ASGIClient(create_app(cfg), headers=headers)


def test_empty_hf_cache_falls_back_to_tfidf_without_network_retries(tmp_path: Path, monkeypatch) -> None:
    empty_hf = tmp_path / "empty_hf"
    empty_hf.mkdir()
    monkeypatch.setenv("HF_HOME", str(empty_hf))
    t0 = time.monotonic()
    m = HybridStartupMatcher(auto_download_embeddings=False)
    elapsed = time.monotonic() - t0
    assert m._embed_model is None
    assert elapsed < 2.0, f"Offline/empty-cache fallback took {elapsed:.2f}s (should be <2s)"


def test_factory_import_has_no_default_db_side_effect() -> None:
    default_db = ROOT_DIR / "reachmap.db"
    existed_before = default_db.exists()
    assert callable(create_app)
    if not existed_before:
        assert not default_db.exists()


def test_cv_parser_no_silent_bengaluru_and_separates_interests() -> None:
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    s0 = samples[0]
    facts = parse_profile_facts(
        cv_text=s0["cv_text"],
        shipped_answer=s0["shipped_answer"],
        interests_answer=s0["interests_answer"],
    )
    assert facts.name == "Aarav Mehta"
    assert facts.location == "Bengaluru"
    assert "Python" in facts.skills
    assert "FastAPI" in facts.skills
    assert "RAG" in facts.skills

    # Missing city must stay empty instead of silently inventing Bengaluru;
    # skill listed only in interests_answer must not enter evidenced CV skills.
    sparse = parse_profile_facts(
        cv_text="Asha Menon\nBuilt web backends in Python and FastAPI.",
        shipped_answer="",
        interests_answer="Interested in learning Haskell or Rust compilers.",
    )
    assert sparse.name == "Asha Menon"
    assert sparse.location == ""
    assert sparse.preferred_locations == []
    assert "Python" in sparse.skills
    assert "Haskell" not in sparse.skills
    assert "Rust" not in sparse.skills


def test_email_finder_offline_patterns_and_cost_scope() -> None:
    candidates = generate_email_candidates("Pratyush Kumar", "sarvam.ai")
    assert candidates[0].pattern == "{first}@{domain}"
    assert candidates[0].masked_example == "p***@sarvam.ai"
    assert all("%" not in c.confidence for c in candidates)

    res = verify_email_pattern("Pratyush Kumar", "sarvam.ai", run_live_dns=False)
    assert res.domain == "sarvam.ai"
    assert res.recipient_accepted is False
    assert "mailbox_verified" not in type(res).model_fields
    assert len(res.cost_tiers) >= 4
    assert res.cost_tiers[0].implemented_in_reachmap is True
    assert all(not t.implemented_in_reachmap for t in res.cost_tiers[1:])
    assert "1 candidate" in res.cost_tiers[1].pipeline_steps or "1 pattern" in res.cost_tiers[1].billing_basis


def test_ssrf_blocks_private_hosts_and_non_curated_live_domains(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    # Missing session must fail with 401 on email pattern verification too
    anon = ASGIClient(create_app(_make_settings(tmp_path)))
    assert (
        anon.post(
            "/api/email/verify-pattern",
            json={"founder_name": "Test", "domain": "sarvam.ai", "run_live_dns": False},
        ).status_code
        == 401
    )

    for bad in ("127.0.0.1", "http://169.254.169.254/latest", "localhost", "metadata.internal"):
        resp = client.post(
            "/api/email/verify-pattern",
            json={"founder_name": "Test", "domain": bad, "run_live_dns": True},
        )
        assert resp.status_code == 400

    # Arbitrary non-curated public domain blocked from live DNS/HTTP probing
    arbitrary_live = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Test User", "domain": "arbitrary-external-domain.com", "run_live_dns": True},
    )
    assert arbitrary_live.status_code == 400

    # Offline pattern generation still works cleanly for valid public hostname
    arbitrary_off = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Test User", "domain": "arbitrary-external-domain.com", "run_live_dns": False},
    )
    assert arbitrary_off.status_code == 200
    assert arbitrary_off.json()["dns_checked"] is False


def test_dataset_auditable_sources_field_sources_and_nuplay() -> None:
    from app.matcher import HybridStartupMatcher

    matcher = HybridStartupMatcher()
    assert len(matcher.startups) == 70
    for s in matcher.startups:
        assert len(s.source_urls) >= 1, f"{s.company} missing clickable source_urls"
        assert s.last_verified or s.last_checked

    nuplay = matcher.by_id["nurix-ai"]
    assert "NuPlay" in nuplay.company
    assert nuplay.domain == "nuplay.ai"
    assert nuplay.field_sources

    for top_id in (
        "sarvam-ai", "composio", "truefoundry", "portkey", "maxim-ai",
        "raga-ai", "signoz", "appsmith", "smallest-ai", "limechat",
        "sprinto", "gushwork", "nurix-ai", "scapia", "postman", "devrev",
        "chatwoot", "keploy", "frappe", "plane", "zerodha", "cashfree",
        "zoho", "paytm", "delhivery", "zomato", "quick-heal", "skyroot",
    ):
        rec = matcher.by_id[top_id]
        assert rec.field_sources, f"{top_id} missing per-field citations"
        assert rec.field_sources.get("founder"), f"{top_id} missing founder citation"
        assert rec.field_checks, f"{top_id} missing reproducible field_checks status"

    # Reproducible HTML screening audit report should match tightened passage/proximity counts
    audit_path = ROOT_DIR / "data" / "source_content_audit.json"
    assert audit_path.exists()
    audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit_data["total_startups"] == 70
    assert audit_data["records_with_field_sources"] >= 69
    assert audit_data["founder_html_tokens_screened_count"] >= 68
    assert audit_data["all_four_fields_html_tokens_screened_count"] >= 64
    assert audit_data.get("human_reviewed_count") == 0
    # Verify "India" alone never validates stage_and_location (NuPlay AI stays non-screened while SigNoz & Convin pass)
    audit_by_id = {r["id"]: r for r in audit_data["records"]}
    assert audit_by_id["nurix-ai"]["field_checks"]["stage_and_location"] != "html_tokens_screened"
    assert audit_by_id["signoz"]["field_checks"]["stage_and_location"] == "html_tokens_screened"
    assert audit_by_id["convin"]["field_checks"]["founder"] == "html_tokens_screened"
    assert audit_by_id["convin"]["field_checks"]["stage_and_location"] == "html_tokens_screened"
    assert audit_by_id["neysa"]["field_checks"] == {}
    assert audit_by_id["maxim-ai"]["field_evidence"]["founder"]["evidence_excerpt"]

    # Every URL referenced inside field_sources must exist in that startup's checked source_urls
    for s in matcher.startups:
        for field, urls in (s.field_sources or {}).items():
            for u in urls:
                assert u in s.source_urls, f"{s.company} field_sources[{field}] url missing from source_urls: {u}"


def test_tfidf_fallback_scores_non_trivial() -> None:
    from app.matcher import HybridStartupMatcher

    matcher = HybridStartupMatcher()
    matcher._embed_model = None
    matcher._startup_embeddings = None
    scores = matcher._semantic_scores("Python FastAPI AI agents evaluation ChromaDB RAG")
    assert len(scores) == len(matcher.startups)
    assert max(scores) > min(scores) >= 0.0


def test_safety_blocks_subdomains_allowlist_and_requires_smtp_opt_in(tmp_path: Path) -> None:
    blocked = {"sarvam.ai", "composio.dev"}

    for bad in ("pratyush@sarvam.ai", "founder@mail.sarvam.ai", "team@api.composio.dev"):
        try:
            validate_safe_test_recipient(bad, blocked)
            assert False, f"Should have blocked {bad}"
        except ValueError as exc:
            assert "Safety block" in str(exc)

    try:
        validate_safe_test_recipient("stranger@gmail.com", blocked, allowlist=("owner@gmail.com",))
        assert False, "Should have blocked unallowlisted recipient"
    except ValueError as exc:
        assert "allowlist" in str(exc).lower()

    assert validate_safe_test_recipient("owner@gmail.com", blocked, allowlist=("owner@gmail.com",)) == "owner@gmail.com"

    # Even with public_demo_mode=False & full SMTP env, allow_smtp_self=False keeps SMTP disabled
    misconfigured_cfg = _make_settings(
        tmp_path,
        public_demo_mode=False,
        allow_smtp_self=False,
        smtp_host="smtp.example.com",
        smtp_user="u",
        smtp_password="p",
        test_recipient_allowlist=("owner@gmail.com",),
    )
    dummy_draft = EmailDraft(
        id="d1",
        profile_id="p1",
        startup_id="maxim-ai",
        company="Maxim AI",
        founder_name="Vaibhavi Gangwar",
        founder_role="CEO",
        masked_recipient="v***@getmaxim.ai",
        angle="founder_chat",
        subject="Hello",
        body="Body text",
        generator_mode="grounded-nlg",
        grounding=GroundingReport(status="checks_passed"),
        created_at="2026-12-06T00:00:00Z",
        updated_at="2026-12-06T00:00:00Z",
    )
    try:
        send_via_smtp_self(dummy_draft, "owner@gmail.com", blocked, misconfigured_cfg)
        assert False, "allow_smtp_self=False should prevent accidental live SMTP"
    except ValueError as exc:
        assert "ALLOW_LOCAL_SMTP_SELF" in str(exc)


def test_session_isolation_and_profile_deletion(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path)
    app = create_app(cfg)
    client_a = ASGIClient(app, headers={"X-ReachMap-Session": SESSION_A})
    client_b = ASGIClient(app, headers={"X-ReachMap-Session": SESSION_B})
    client_anon = ASGIClient(app)

    assert client_anon.get("/api/profile/latest").status_code == 401

    samples = client_a.get("/api/sample-profiles").json()
    p_resp = client_a.post(
        "/api/profile",
        json={
            "cv_text": samples[0]["cv_text"],
            "shipped_answer": samples[0]["shipped_answer"],
            "interests_answer": samples[0]["interests_answer"],
        },
    )
    pid = p_resp.json()["id"]

    drafts = client_a.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": False},
    ).json()
    did = drafts[0]["id"]
    sent = client_a.post(
        "/api/outreach/send",
        json={"draft_id": did, "mode": "simulated", "test_recipient_email": "me@example.com"},
    ).json()
    oid = sent["id"]

    assert client_b.get("/api/profile/latest").json() is None
    assert client_b.get("/api/drafts").json() == []
    assert client_b.get("/api/outreach").json() == []
    assert client_b.post("/api/matches", json={"profile_id": pid}).status_code == 404
    assert client_b.put(f"/api/drafts/{did}", json={"subject": "x", "body": "y"}).status_code == 404
    assert client_b.patch(f"/api/outreach/{oid}", json={"status": "replied"}).status_code == 404
    assert client_b.delete(f"/api/profile/{pid}").status_code == 404

    assert client_a.delete(f"/api/profile/{pid}").status_code == 200
    assert client_a.get("/api/profile/latest").json() is None
    assert client_a.get("/api/drafts").json() == []
    assert client_a.get("/api/outreach").json() == []


def test_continuous_ttl_blocks_expired_profile_on_read(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    p = client.post("/api/profile", json={"cv_text": "Test User\nPython developer", "shipped_answer": "", "interests_answer": ""})
    pid = p.json()["id"]
    assert client.get("/api/profile/latest").json()["id"] == pid

    # Backdate profile past 24h TTL directly in SQLite and verify immediate read triggers purge
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
    with sqlite3.connect(str(tmp_path / "test_reachmap.db")) as conn:
        conn.execute("UPDATE profiles SET created_at = ? WHERE id = ?", (old_ts, pid))

    assert client.get("/api/profile/latest").json() is None
    assert client.post("/api/matches", json={"profile_id": pid}).status_code == 404


def test_streaming_pdf_size_limit_returns_413(tmp_path: Path) -> None:
    client = _make_client(tmp_path, max_pdf_bytes=1024)
    oversized = b"%PDF-1.4\n" + (b"0" * 5000)
    resp = client.post(
        "/api/profile/parse-pdf",
        files={"file": ("big.pdf", oversized, "application/pdf")},
    )
    assert resp.status_code == 413


def test_rate_limiter_enforces_ip_even_when_session_rotates_and_ignores_spoofed_xff(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, rate_limit_max_requests=2))
    # Rotate both X-ReachMap-Session and spoofed X-Forwarded-For -> trust_proxy_headers=False ignores XFF
    for i in range(2):
        c = ASGIClient(
            app,
            headers={
                "X-ReachMap-Session": f"rotating_session_{i}_1234567890",
                "X-Forwarded-For": f"203.0.113.{10 + i}",
            },
        )
        assert (
            c.post(
                "/api/email/verify-pattern",
                json={"founder_name": "Pratyush Kumar", "domain": "sarvam.ai", "run_live_dns": False},
            ).status_code
            == 200
        )
    c3 = ASGIClient(
        app,
        headers={
            "X-ReachMap-Session": "rotating_session_2_1234567890",
            "X-Forwarded-For": "203.0.113.99",
        },
    )
    assert (
        c3.post(
            "/api/email/verify-pattern",
            json={"founder_name": "Pratyush Kumar", "domain": "sarvam.ai", "run_live_dns": False},
        ).status_code
        == 429
    )


def test_middleware_rejects_oversized_content_length_before_multipart(tmp_path: Path) -> None:
    client = _make_client(tmp_path, max_pdf_bytes=1024)
    oversized = b"x" * (1024 + 600 * 1024)
    resp = client.post(
        "/api/profile/parse-pdf",
        content=oversized,
        headers={"Content-Type": "multipart/form-data; boundary=abc"},
    )
    assert resp.status_code == 413


def test_multi_cv_layouts_project_picker_and_uncited_hook_guard() -> None:
    from app.email_generator import generate_cold_email
    from app.matcher import HybridStartupMatcher

    matcher = HybridStartupMatcher()
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    # Test bundled second profile (FinTech / Distributed Systems, Mumbai)
    s1 = samples[1]
    f1 = parse_profile_facts(
        cv_text=s1["cv_text"],
        shipped_answer=s1["shipped_answer"],
        interests_answer=s1["interests_answer"],
    )
    assert f1.name == "Ananya Deshmukh"
    assert f1.location == "Mumbai"
    assert "Go" in f1.skills
    assert "ClickHouse" in f1.skills
    assert "PayTrace" in f1.projects
    assert "Skills" not in f1.projects
    prof1 = UserProfile(
        id="p_s1",
        cv_text=s1["cv_text"],
        shipped_answer=s1["shipped_answer"],
        interests_answer=s1["interests_answer"],
        extracted=f1,
        created_at="2026-12-06T00:00:00Z",
    )
    ranked1 = matcher.rank(prof1)
    assert len(ranked1) == 70

    # Test noisy CV without city where an Experience title shares tokens vs a Projects entry
    noisy_cv = (
        "Rohan Verma\n"
        "Experience\n"
        "Python Backend Systems Engineer\n"
        "Projects\n"
        "- Built LedgerSync | Python, FastAPI, PostgreSQL real-time reconciliation microservice.\n"
    )
    f_noisy = parse_profile_facts(noisy_cv, "", "")
    assert f_noisy.location == ""
    prof_noisy = UserProfile(
        id="p_noisy",
        cv_text=noisy_cv,
        shipped_answer="",
        interests_answer="",
        extracted=f_noisy,
        created_at="2026-12-06T00:00:00Z",
    )
    uncited_startup = next(s for s in matcher.startups if not s.field_sources)
    match_uncited = next(m for m in matcher.rank(prof_noisy) if m.startup.id == uncited_startup.id)
    draft_bn = generate_cold_email(prof_noisy, match_uncited, angle="builder_note", use_ollama=False)
    assert "LedgerSync" in draft_bn.body
    assert "Bengaluru" not in draft_bn.body
    assert uncited_startup.recent_hook.rstrip(".").lower() not in draft_bn.body.lower()

    # Also ensure a startup WITH a recent_hook URL whose HTML screening did NOT pass omits recent_hook in builder_note!
    base_match = next(m for m in matcher.rank(prof_noisy) if (m.startup.field_sources or {}).get("recent_hook"))
    unscreened_startup = base_match.startup.model_copy(
        update={"field_checks": {**(base_match.startup.field_checks or {}), "recent_hook": "http_ok_token_not_found"}}
    )
    match_partial = base_match.model_copy(update={"startup": unscreened_startup})
    draft_partial_bn = generate_cold_email(prof_noisy, match_partial, angle="builder_note", use_ollama=False)
    assert unscreened_startup.recent_hook.rstrip(".").lower() not in draft_partial_bn.body.lower()


def test_grounding_isolates_candidate_metrics_from_company_copy() -> None:
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    facts = parse_profile_facts(samples[0]["cv_text"])
    prof = UserProfile(
        id="p1",
        cv_text=samples[0]["cv_text"],  # contains '35%' synthetic metric
        shipped_answer="",
        interests_answer="",
        extracted=facts,
        created_at="2026-12-06T00:00:00Z",
    )
    startup_with_number = StartupRecord(
        id="testco",
        company="TestCo",
        domain="testco.ai",
        website="https://testco.ai",
        hq_city="Bengaluru",
        india_hubs=["Bengaluru"],
        remote_friendly=True,
        stage="Seed",
        sector="AI Tools",
        one_liner="Achieves 99% uptime and 4 years of enterprise contracts.",
        why_work_here="Small team",
        tech_stack=["Python"],
        domain_tags=["AI"],
        recent_hook="Scaling 99% reliability benchmarks",
        source_notes="Test",
        founder=FounderInfo(
            name="Founder Name",
            role="CEO",
            education="IIT",
            university_short="IIT",
            bio="Bio",
            email_pattern="{first}@{domain}",
            masked_email="f***@testco.ai",
        ),
    )

    # Number '99%' and '4 years' in company copy must NOT validate candidate claims in draft body!
    bad = verify_draft_grounding(
        subject="Hello",
        body="Hi, Aarav Mehta here at TestCo. I achieved 99% accuracy with 4 years of production systems.",
        profile=prof,
        startup=startup_with_number,
    )
    assert bad.status == "warning"
    assert "99%" in bad.unverified_metrics
    assert "4 years" in bad.unverified_metrics

    ok = verify_draft_grounding(
        subject="Hello",
        body="Hi, Aarav Mehta here at TestCo with 35% latency reduction on PromptGate.",
        profile=prof,
        startup=startup_with_number,
    )
    assert ok.status == "checks_passed"
    assert "35%" in ok.checked_metrics


def test_end_to_end_api_flow_and_simulated_followup_copy(tmp_path: Path) -> None:
    client = _make_client(tmp_path, public_demo_mode=True, embedding_mode="auto")

    health = client.get("/api/health").json()
    assert health["startups_count"] == 70
    assert health["public_demo_mode"] is True
    assert health["smtp_self_enabled"] is False
    assert health["data_scope"]["total_startups"] == 70
    assert health["data_scope"]["oss_indexed_count"] >= 24
    assert health["data_scope"]["bengaluru_share_pct"] < 60.0
    assert len(health["data_scope"]["city_counts"]) >= 8
    assert health["data_scope"]["human_reviewed_count"] == 0

    samples = client.get("/api/sample-profiles").json()
    pid = client.post(
        "/api/profile",
        json={
            "cv_text": samples[0]["cv_text"],
            "shipped_answer": samples[0]["shipped_answer"],
            "interests_answer": samples[0]["interests_answer"],
        },
    ).json()["id"]

    matches = client.post("/api/matches", json={"profile_id": pid}).json()
    assert len(matches) == 70
    assert "pool-relative" in matches[0]["score_note"].lower()

    drafts = client.post(
        "/api/drafts/generate",
        json={
            "profile_id": pid,
            "startup_ids": [matches[0]["startup"]["id"], matches[1]["startup"]["id"]],
            "angle": "founder_chat",
            "use_ollama": False,
        },
    ).json()
    assert drafts[0]["grounding"]["status"] == "checks_passed"
    assert "attached my resume" not in drafts[0]["body"].lower()
    assert "i've been following" not in drafts[0]["body"].lower()

    sent = client.post(
        "/api/outreach/send",
        json={"draft_id": drafts[0]["id"], "mode": "simulated", "test_recipient_email": "me@example.com"},
    ).json()
    fu = client.post(f"/api/outreach/{sent['id']}/follow-up").json()
    assert fu["subject"].startswith("[Simulated Follow-Up Template]")
    assert "no real email was sent earlier" in fu["body"].lower()


def test_delete_session_clears_multiple_profiles_drafts_and_outreach(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path))
    client_a = ASGIClient(app, headers={"X-ReachMap-Session": SESSION_A})
    client_b = ASGIClient(app, headers={"X-ReachMap-Session": SESSION_B})

    # Profile A + draft + simulated outreach in SESSION_A
    p1 = client_a.post(
        "/api/profile",
        json={"cv_text": "First Candidate\nBuilt Python tools.", "shipped_answer": "", "interests_answer": ""},
    ).json()["id"]
    d1 = client_a.post(
        "/api/drafts/generate",
        json={"profile_id": p1, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": False},
    ).json()[0]["id"]
    client_a.post("/api/outreach/send", json={"draft_id": d1, "mode": "simulated"})

    # Second profile P2 created later in the same session, plus separate SESSION_B profile
    p2 = client_a.post(
        "/api/profile",
        json={"cv_text": "Second Candidate\nBuilt Go APIs.", "shipped_answer": "", "interests_answer": ""},
    ).json()["id"]
    pb = client_b.post(
        "/api/profile",
        json={"cv_text": "Other Session User\nRust systems.", "shipped_answer": "", "interests_answer": ""},
    ).json()["id"]
    assert client_a.get("/api/profile/latest").json()["id"] == p2

    # Session-wide Delete My Data removes BOTH P1 and P2, plus all session drafts & outreach
    del_resp = client_a.delete("/api/session")
    assert del_resp.status_code == 200
    assert del_resp.json()["profiles_deleted"] == 2
    assert client_a.get("/api/profile/latest").json() is None
    assert client_a.get("/api/drafts").json() == []
    assert client_a.get("/api/outreach").json() == []
    assert client_b.get("/api/profile/latest").json()["id"] == pb


def test_draft_grounding_provenance_and_ollama_mode(tmp_path: Path, monkeypatch) -> None:
    from app import email_generator

    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    app = create_app(_make_settings(tmp_path))
    client = ASGIClient(app, headers={"X-ReachMap-Session": SESSION_A})
    pid = client.post(
        "/api/profile",
        json={
            "cv_text": samples[0]["cv_text"],
            "shipped_answer": samples[0]["shipped_answer"],
            "interests_answer": samples[0]["interests_answer"],
        },
    ).json()["id"]

    # Patch httpx.Client inside factory/email_generator to simulate reachable local Ollama cleanly
    class _FakeResp:
        def __init__(self, status_code: int, data: dict):
            self.status_code = status_code
            self._data = data

        def json(self) -> dict:
            return self._data

    ollama_replies: list[str] = [
        (
            "Subject: Python evals note for Maxim AI\n\n"
            "Hi Vaibhavi,\n\n"
            "I'm Aarav Mehta. Looking at Maxim AI's public work in AI evaluation & observability, "
            "I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation.\n\n"
            "I built PromptGate using Python and ChromaDB.\n\nBest,\nAarav Mehta"
        ),
        (
            # 2a. Conversational preamble before Subject: -> must reject cleanly
            "Sure, here is a personalized cold email:\n"
            "Subject: Python evals note for Maxim AI\n\n"
            "Hi Vaibhavi,\n\nI'm Aarav Mehta. Looking at Maxim AI's public work in AI evaluation & observability, "
            "I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation.\n\nBest,\nAarav Mehta"
        ),
        (
            # 2b. Missing Subject: header -> must reject cleanly
            "Hello Vaibhavi, I'm Aarav Mehta. Looking at Maxim AI's public work in AI evaluation & observability, "
            "I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation."
        ),
        (
            # 2c. Omitted required hook sentence -> must reject cleanly
            "Subject: Python note for Maxim AI\n\n"
            "Hi Vaibhavi,\n\nI'm Aarav Mehta building Python systems and would love a quick chat about Maxim AI.\n\nBest,\nAarav Mehta"
        ),
        (
            # 2d. Disallowed qualitative exaggeration ("world-class", "10x") + unsupported skill/metric
            "Subject: Scaling Maxim AI\n\n"
            "Hi Vaibhavi,\n\nI'm Aarav Mehta. Looking at Maxim AI's public work in AI evaluation & observability, "
            "I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation. "
            "I am a world-class Kubernetes builder who improved latency 10x by 98%."
        ),
    ]

    class _FakeHttpxClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

        def get(self, url: str):
            if url.endswith("/api/tags"):
                return _FakeResp(200, {"models": [{"name": "mistral:latest"}]})
            return _FakeResp(404, {})

        def post(self, url: str, json=None):
            if url.endswith("/api/generate"):
                return _FakeResp(200, {"response": ollama_replies.pop(0)})
            return _FakeResp(404, {})

    import app.factory as factory_mod

    monkeypatch.setattr(factory_mod.httpx, "Client", _FakeHttpxClient)
    monkeypatch.setattr(email_generator.httpx, "Client", _FakeHttpxClient)

    health = client.get("/api/health").json()
    assert health["ollama_reachable"] is True
    assert health["ollama_experimental"] is True
    assert "grounded-nlg" in health["ollama_status_note"]

    # 1. Valid grounded Ollama output succeeds and surfaces provenance with no fallback reason
    ok_draft = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": True},
    ).json()[0]
    assert ok_draft["generator_mode"] == "ollama (mistral:latest)"
    assert ok_draft["grounding"]["ollama_attempted"] is True
    assert ok_draft["grounding"]["fallback_reason"] == ""
    assert ok_draft["grounding"]["check_label"] == "Token & Metric Check Passed"
    assert any("Vaibhavi Gangwar" in f for f in ok_draft["grounding"]["facts_used"])
    assert any("elevationcapital.com" in u for u in ok_draft["grounding"]["citations_used"])

    # 2. All 4 unsafe/malformed Ollama outputs reject to grounded-nlg and record sanitized fallback_reason
    expected_reasons = [
        "missing_subject_prefix",
        "missing_subject_prefix",
        "missing_required_hook",
        "disallowed_phrase",
    ]
    for exp_reason in expected_reasons:
        fallback = client.post(
            "/api/drafts/generate",
            json={"profile_id": pid, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": True},
        ).json()[0]
        assert fallback["generator_mode"] == "grounded-nlg"
        assert fallback["grounding"]["ollama_attempted"] is True
        assert fallback["grounding"]["fallback_reason"] == exp_reason
        assert "Sure, here is" not in fallback["subject"]
        assert "Kubernetes" not in fallback["body"]
        assert "world-class" not in fallback["body"]

    # 2b. Timeout exception records sanitized 'timeout_exceeded'
    class _TimeoutHttpxClient(_FakeHttpxClient):
        def post(self, url: str, json=None):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(email_generator.httpx, "Client", _TimeoutHttpxClient)
    timeout_fallback = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": True},
    ).json()[0]
    assert timeout_fallback["generator_mode"] == "grounded-nlg"
    assert timeout_fallback["grounding"]["ollama_attempted"] is True
    assert timeout_fallback["grounding"]["fallback_reason"] == "timeout_exceeded"

    # 2c. Unreachable Ollama health endpoint records 'ollama_endpoint_unreachable'
    class _DownHttpxClient(_FakeHttpxClient):
        def get(self, url: str):
            return _FakeResp(503, {})

    monkeypatch.setattr(factory_mod.httpx, "Client", _DownHttpxClient)
    down_fallback = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["maxim-ai"], "angle": "founder_chat", "use_ollama": True},
    ).json()[0]
    assert down_fallback["generator_mode"] == "grounded-nlg"
    assert down_fallback["grounding"]["ollama_attempted"] is True
    assert down_fallback["grounding"]["fallback_reason"] == "ollama_endpoint_unreachable"

    # Restore fake client for remaining assertions
    monkeypatch.setattr(factory_mod.httpx, "Client", _FakeHttpxClient)
    monkeypatch.setattr(email_generator.httpx, "Client", _FakeHttpxClient)

    # 3. Uncited URL-only startup never fabricates static prior-company hook and flags provenance caution
    uncited_draft = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["neysa"], "angle": "founder_chat", "use_ollama": False},
    ).json()[0]
    assert uncited_draft["grounding"]["citations_used"] == []
    assert "curated static notes" in uncited_draft["grounding"]["qualitative_caution"].lower()

    # 4. Priority 4/4 startup (Composio) and genuine partial startup (NuPlay AI: 3/4 partial — city missing)
    composio_draft = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["composio"], "angle": "founder_chat", "use_ollama": False},
    ).json()[0]
    comp_prov = {p["field"]: p for p in composio_draft["grounding"]["claim_provenance"]}
    assert comp_prov["founder"]["status"] == "html_tokens_screened"
    assert comp_prov["stage_and_location"]["status"] == "html_tokens_screened"

    partial_draft = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["nurix-ai"], "angle": "founder_chat", "use_ollama": False},
    ).json()[0]
    caution_low = partial_draft["grounding"]["qualitative_caution"].lower()
    assert "stage_and_location" in caution_low
    prov_by_field = {p["field"]: p for p in partial_draft["grounding"]["claim_provenance"]}
    assert prov_by_field["founder"]["status"] == "html_tokens_screened"
    assert prov_by_field["stage_and_location"]["status"] == "http_ok_partial_match"


def test_source_audit_excerpts_strictly_contain_claimed_tokens() -> None:
    import re

    audit = json.loads((ROOT_DIR / "data" / "source_content_audit.json").read_text(encoding="utf-8"))
    for rec in audit["records"]:
        for fld, det in rec["field_evidence"].items():
            if det["status"] == "html_tokens_screened":
                excerpt_low = det["evidence_excerpt"].lower()
                assert det["evidence_url"], f"{rec['company']} {fld} missing evidence_url"
                for tok in det["matched_tokens"]:
                    assert re.search(
                        rf"(?<![a-z0-9]){re.escape(tok.lower())}(?![a-z0-9])",
                        excerpt_low,
                    ), f"Excerpt for {rec['company']} ({fld}) missing token {tok!r}: {det['evidence_excerpt']}"
            if fld == "stage_and_location" and det.get("urls"):
                assert "components" in det
                assert "city" in det["components"] and "stage" in det["components"]


def test_founder_email_research_sample_and_safe_smtp_canary_verification(tmp_path: Path, monkeypatch) -> None:
    import app.email_finder as email_finder_mod

    client = _make_client(tmp_path)
    sample = client.get("/api/email/research-sample").json()
    assert sample["summary"]["startups_investigated"] == 10
    assert len(sample["records"]) == 10
    assert sample["summary"]["catch_all_domains_confirmed"] == sum(
        1 for r in sample["records"] if r["catch_all"] is True
    )
    assert sample["summary"]["non_catch_all_domains_confirmed"] == sum(
        1 for r in sample["records"] if r["catch_all"] is False
    )
    by_id = {r["startup_id"]: r for r in sample["records"]}
    assert by_id["truefoundry"]["status"] == "oss_public_and_rcpt_accepted"
    assert by_id["truefoundry"]["canary_smtp_code"] == 550
    assert by_id["truefoundry"]["target_smtp_code"] == 250
    assert by_id["sprinto"]["catch_all"] is True
    assert by_id["sprinto"]["recipient_accepted"] is False
    # Verify public data preserves masking
    for r in sample["records"]:
        assert "***" in r["masked_email"], f"Unmasked email leaked in public sample: {r}"

    # Verify Composio OSS-discovered {first}.{l}@ convention prioritizes first in candidate patterns
    offline_comp = verify_email_pattern("Karan Vaidya", "composio.dev", run_live_dns=False)
    assert offline_comp.candidates[0].pattern == "{first}.{l}@{domain}"
    assert offline_comp.discovery_sources

    # Verify non-sending SMTP canary probe uses MAIL FROM:<> (no unowned sender domain),
    # validates EHLO/MAIL FROM responses before RCPT TO, and NEVER invokes DATA/sendmail
    probe_instances: list["_MockSMTP"] = []

    class _MockSMTP:
        def __init__(self, host, port, timeout=5.0) -> None:
            self.host = host
            self.calls: list[str] = []
            probe_instances.append(self)

        def ehlo(self, name):
            self.calls.append(f"ehlo:{name}")
            return (250, b"2.0.0 Hello")

        def mail(self, sender):
            self.calls.append(f"mail:{sender}")
            if self.host.startswith("rejectmail"):
                return (550, b"5.7.1 Null sender disallowed")
            return (250, b"2.1.0 OK")

        def rcpt(self, addr: str):
            self.calls.append(f"rcpt:{addr}")
            if "canary" in addr:
                return (250 if self.host.startswith("catchall") else 550, b"synthetic canary response")
            return (250, b"2.1.5 OK")

        def data(self, *args, **kwargs):
            raise AssertionError("Safe canary verifier must NEVER invoke SMTP DATA!")

        def sendmail(self, *args, **kwargs):
            raise AssertionError("Safe canary verifier must NEVER send emails!")

        def quit(self) -> None:
            self.calls.append("quit")

    monkeypatch.setattr(email_finder_mod.smtplib, "SMTP", _MockSMTP)
    monkeypatch.setattr(email_finder_mod, "_assert_public_routable_host", lambda host: {"93.184.216.34"})

    # 1. Non-catch-all MX records server RCPT acceptance (delivery not confirmed) when canary returns 550
    monkeypatch.setattr(
        email_finder_mod,
        "lookup_domain_dns",
        lambda dom: {
            "mx_valid": True,
            "mx_hosts": ["aspmx.l.google.com"],
            "inferred_provider": "Google Workspace",
            "has_spf": True,
            "has_dmarc": True,
            "catch_all_risk": "High",
            "error_note": "",
        },
    )
    monkeypatch.setattr(email_finder_mod, "lookup_public_mailto", lambda dom: [])
    res_verified = client.post(
        "/api/email/verify-pattern",
        json={
            "founder_name": "Abhishek Choudhary",
            "domain": "truefoundry.com",
            "run_live_dns": True,
            "probe_smtp_rcpt": True,
        },
    ).json()
    assert res_verified["recipient_accepted"] is True
    assert res_verified["catch_all_status"] == "non_catch_all"
    assert "synthetic canary rejected (550)" in res_verified["smtp_probe_note"]
    assert "accepted by server" in res_verified["smtp_probe_note"]
    assert "delivery not confirmed" in res_verified["smtp_probe_note"]
    assert "mail:" in probe_instances[-1].calls
    assert all("example.org" not in c for c in probe_instances[-1].calls)

    # 2. Catch-all MX marks recipient_accepted=False when canary returns 250
    monkeypatch.setattr(
        email_finder_mod,
        "lookup_domain_dns",
        lambda dom: {
            "mx_valid": True,
            "mx_hosts": ["catchall-mx.example.com"],
            "inferred_provider": "Proofpoint / Enterprise",
            "has_spf": True,
            "has_dmarc": True,
            "catch_all_risk": "High",
            "error_note": "",
        },
    )
    res_catchall = client.post(
        "/api/email/verify-pattern",
        json={
            "founder_name": "Rohit Agarwal",
            "domain": "portkey.ai",
            "run_live_dns": True,
            "probe_smtp_rcpt": True,
        },
    ).json()
    assert res_catchall["recipient_accepted"] is False
    assert res_catchall["catch_all_status"] == "catch_all"

    # 3. Rejected MAIL FROM stops cleanly before RCPT TO instead of misreading sequence error
    monkeypatch.setattr(
        email_finder_mod,
        "lookup_domain_dns",
        lambda dom: {
            "mx_valid": True,
            "mx_hosts": ["rejectmail.example.com"],
            "inferred_provider": "Custom MX",
            "has_spf": True,
            "has_dmarc": True,
            "catch_all_risk": "Moderate",
            "error_note": "",
        },
    )
    res_mail_reject = client.post(
        "/api/email/verify-pattern",
        json={
            "founder_name": "Pratyush Kumar",
            "domain": "sarvam.ai",
            "run_live_dns": True,
            "probe_smtp_rcpt": True,
        },
    ).json()
    assert res_mail_reject["recipient_accepted"] is False
    assert res_mail_reject["catch_all_status"] == "inconclusive"
    assert "stopped at MAIL FROM (550" in res_mail_reject["smtp_probe_note"]
    assert not any(c.startswith("rcpt:") for c in probe_instances[-1].calls)


def test_cors_restriction_draft_id_caps_and_matches_rate_limit(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path, rate_limit_max_requests=3)
    client = ASGIClient(create_app(cfg), headers={"X-ReachMap-Session": "sess_hardened_limits"})

    # 1. CORS restricts untrusted origins while permitting configured origins
    evil_preflight = client.request(
        "OPTIONS",
        "/api/health",
        headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in evil_preflight.headers

    ok_preflight = client.request(
        "OPTIONS",
        "/api/health",
        headers={"Origin": "https://vatsal-reachmap.13-205-173-135.sslip.io", "Access-Control-Request-Method": "GET"},
    )
    assert ok_preflight.headers.get("access-control-allow-origin") == "https://vatsal-reachmap.13-205-173-135.sslip.io"

    # 2. DraftCreateRequest caps >10 startup_ids and deduplicates duplicates
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    pid = client.post(
        "/api/profile",
        json={
            "cv_text": samples[0]["cv_text"],
            "shipped_answer": samples[0]["shipped_answer"],
            "interests_answer": samples[0]["interests_answer"],
        },
    ).json()["id"]
    too_many = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": [f"s{i}" for i in range(11)], "use_ollama": False},
    )
    assert too_many.status_code == 422

    dedup = client.post(
        "/api/drafts/generate",
        json={"profile_id": pid, "startup_ids": ["sarvam-ai", "sarvam-ai"], "use_ollama": False},
    )
    assert dedup.status_code == 200
    assert len(dedup.json()) == 1

    # 3. /api/matches enforces sliding-window rate limit (429 after 3 calls)
    for _ in range(3):
        assert client.post("/api/matches", json={"profile_id": pid}).status_code == 200
    assert client.post("/api/matches", json={"profile_id": pid}).status_code == 429

    # 4. /api/health reports deployed_commit cleanly
    health = client.get("/api/health").json()
    assert isinstance(health.get("deployed_commit"), str) and health["deployed_commit"]


def test_live_oss_discovery_pypi_npm_github_attribution_and_no_noreply(tmp_path: Path, monkeypatch) -> None:
    import app.email_finder as email_finder_mod

    with email_finder_mod._LIVE_DISCOVERY_LOCK:
        email_finder_mod._LIVE_DISCOVERY_CACHE.clear()

    class _FakeResp:
        def __init__(self, status_code: int, payload) -> None:
            self.status_code = status_code
            self._payload = payload
            self.extensions = {}

        def json(self):
            return self._payload

    class _FakeHttpClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

        def get(self, url: str):
            if "pypi.org/pypi/truefoundry/json" in url:
                return _FakeResp(
                    200,
                    {"info": {"author": "TrueFoundry Team", "author_email": "Abhishek Choudhary <abhishek@truefoundry.com>"}},
                )
            if "registry.npmjs.org/composio-core" in url:
                return _FakeResp(
                    200,
                    {"maintainers": [{"name": "sampark_inc", "email": "karan.v@composio.dev"}]},
                )
            if "api.github.com/repos/SigNoz/signoz/commits" in url:
                return _FakeResp(
                    200,
                    [
                        {
                            "html_url": "https://github.com/SigNoz/signoz/commit/deadbeef",
                            "author": {"login": "ankitnayan"},
                            "commit": {"author": {"name": "Ankit Nayan", "email": "12345+ankitnayan@users.noreply.github.com"}},
                        },
                        {
                            "html_url": "https://github.com/SigNoz/signoz/commit/6b1d62ba",
                            "author": {"login": "ankitnayan"},
                            "commit": {"author": {"name": "Ankit Nayan", "email": "ankit@signoz.io"}},
                        },
                    ],
                )
            return _FakeResp(404, {})

    monkeypatch.setattr(email_finder_mod, "_assert_public_routable_host", lambda host: {"93.184.216.34"})
    monkeypatch.setattr(email_finder_mod, "lookup_domain_dns", lambda dom: {
        "mx_valid": True,
        "mx_hosts": ["aspmx.l.google.com"],
        "inferred_provider": "Google Workspace",
        "has_spf": True,
        "has_dmarc": True,
        "catch_all_risk": "High",
        "error_note": "",
    })
    monkeypatch.setattr(email_finder_mod, "lookup_public_mailto", lambda dom: [])
    monkeypatch.setattr(email_finder_mod.httpx, "Client", _FakeHttpClient)

    client = _make_client(tmp_path)

    # 1. Live PyPI JSON hit attributes public founder email cleanly and keeps recipient_accepted=False without probe
    tf = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Abhishek Choudhary", "domain": "truefoundry.com", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert tf["discovery_status"] == "public_evidence"
    assert tf["recipient_accepted"] is False
    assert tf["actionable_email"] == "abhishek@truefoundry.com"
    assert "inbox not verified" in tf["actionable_status"].lower()
    assert tf["live_discoveries"][0]["source_kind"] == "PyPI live JSON"
    assert tf["live_discoveries"][0]["masked_email"] == "a***@truefoundry.com"
    assert tf["live_discoveries"][0]["disclosed_email"] == "abhishek@truefoundry.com"
    assert tf["live_discoveries"][0]["evidence_tier"] == "Public Disclosed Contact"
    assert "Abhishek Choudhary" in tf["live_discoveries"][0]["why_belongs"]
    assert "Live OSS" in tf["candidates"][0]["confidence"]

    # 2. Live npm registry discovers {first}.{l}@composio.dev and promotes it dynamically to #1
    comp = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Karan Vaidya", "domain": "composio.dev", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert comp["discovery_status"] == "public_evidence"
    assert comp["actionable_email"] == "karan.v@composio.dev"
    assert comp["live_discoveries"][0]["candidate_pattern"] == "{first}.{l}@{domain}"
    assert comp["candidates"][0]["pattern"] == "{first}.{l}@{domain}"

    # 3. Live GitHub commits filter out noreply addresses and preserve real commit attribution
    sg = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Ankit Nayan", "domain": "signoz.io", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert len(sg["live_discoveries"]) == 1
    assert sg["actionable_email"] == "ankit@signoz.io"
    assert sg["live_discoveries"][0]["masked_email"] == "a***@signoz.io"
    assert "noreply" not in json.dumps(sg)

    # 4. Team-only OSS maintainer address produces an explicitly labeled pattern_guess (NOT public_disclosed)
    monkeypatch.setattr(email_finder_mod, "lookup_domain_dns", lambda dom: {
        "mx_valid": True,
        "mx_hosts": ["aspmx.l.google.com"],
        "inferred_provider": "Google Workspace",
        "has_spf": True,
        "has_dmarc": True,
        "catch_all_risk": "High",
        "error_note": "",
    })
    orig_get = _FakeHttpClient.get

    def _patched_get(self, url: str):
        if "pypi.org/pypi/ragaai-catalyst/json" in url:
            return _FakeResp(200, {"info": {"author": "RagaAI Team", "author_email": "Kiran Scaria <kiran.scaria@raga.ai>"}})
        return orig_get(self, url)

    monkeypatch.setattr(_FakeHttpClient, "get", _patched_get)
    raga = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Gaurav Agarwal", "domain": "raga.ai", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert raga["discovery_status"] == "inferred_from_team_oss"
    assert raga["actionable_email"] == "gaurav.agarwal@raga.ai"
    assert raga["actionable_kind"] == "pattern_guess"
    assert "not disclosed" in raga["actionable_status"].lower()
    assert "publicly disclosed" not in raga["actionable_status"].lower()
    assert raga["live_discoveries"][0]["evidence_tier"] == "Inferred Format from Team OSS"

    # 5. Publicly disclosed personal contact (external domain e.g. gmail) is clearly labeled as personal
    def _patched_get_personal(self, url: str):
        if "api.github.com/repos/hoppscotch/hoppscotch/commits" in url:
            return _FakeResp(
                200,
                [
                    {
                        "html_url": "https://github.com/hoppscotch/hoppscotch/commit/5d1be0b8",
                        "author": {"login": "liyasthomas"},
                        "commit": {"author": {"name": "Liyas Thomas", "email": "liyascthomas@gmail.com"}},
                    }
                ],
            )
        return _patched_get(self, url)

    monkeypatch.setattr(_FakeHttpClient, "get", _patched_get_personal)
    hopp = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Liyas Thomas", "domain": "hoppscotch.io", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert hopp["discovery_status"] == "public_evidence"
    assert hopp["actionable_email"] == "liyascthomas@gmail.com"
    assert hopp["actionable_kind"] == "public_disclosed_personal"
    assert "personal contact" in hopp["actionable_status"].lower()
    assert "inbox not verified" in hopp["actionable_status"].lower()
    assert hopp["live_discoveries"][0]["evidence_tier"] == "Public Disclosed Personal Contact"
    assert hopp["live_discoveries"][0]["deliverability_label"] == "Publicly disclosed personal contact; inbox not verified"
    assert "Saved Benchmark" in hopp["candidates"][0]["confidence"] or "Heuristic" in hopp["candidates"][0]["confidence"]

    # 6. Non-OSS curated domain returns heuristic-only with NO fabricated actionable_email
    non_oss = client.post(
        "/api/email/verify-pattern",
        json={"founder_name": "Vaibhavi Gangwar", "domain": "sarvam.ai", "run_live_dns": True, "probe_smtp_rcpt": False},
    ).json()
    assert non_oss["discovery_status"] == "heuristic_only"
    assert non_oss["actionable_email"] == ""
    assert non_oss["actionable_kind"] == ""


def test_pattern_inference_whole_token_attribution_and_bounded_domain_cache(monkeypatch) -> None:
    import app.email_finder as email_finder_mod

    # 1. Exact pattern inference across all supported name combinations (including {first}{last}!)
    assert email_finder_mod._infer_pattern_from_address("ankit@signoz.io", "signoz.io", "Ankit Nayan") == "{first}@{domain}"
    assert email_finder_mod._infer_pattern_from_address("ankitnayan@signoz.io", "signoz.io", "Ankit Nayan") == "{first}{last}@{domain}"
    assert email_finder_mod._infer_pattern_from_address("ankit.nayan@signoz.io", "signoz.io", "Ankit Nayan") == "{first}.{last}@{domain}"
    assert email_finder_mod._infer_pattern_from_address("ankit.n@signoz.io", "signoz.io", "Ankit Nayan") == "{first}.{l}@{domain}"
    assert email_finder_mod._infer_pattern_from_address("ankitn@signoz.io", "signoz.io", "Ankit Nayan") == "{first}{l}@{domain}"
    assert email_finder_mod._infer_pattern_from_address("anayan@signoz.io", "signoz.io", "Ankit Nayan") == "{f}{last}@{domain}"

    # Verify candidate list includes {first}{last}@{domain} and promotes it to #1 when discovered
    cands = email_finder_mod.generate_email_candidates(
        "Ankit Nayan",
        "signoz.io",
        live_discoveries=[
            email_finder_mod.LiveEmailDiscovery(
                source_kind="GitHub live commit",
                source_url="https://github.com/SigNoz/signoz/commit/abc",
                why_belongs="Verified commit matches Ankit Nayan",
                masked_email="a***@signoz.io",
                candidate_pattern="{first}{last}@{domain}",
                evidence_tier="Public Disclosed Contact",
                fetched_at="2026-12-06 18:00 UTC",
            )
        ],
    )
    assert cands[0].pattern == "{first}{last}@{domain}"
    assert any(c.pattern == "{first}{last}@{domain}" for c in cands)

    # 2. Whole-token matching rejects substring collisions (Ann Lee vs Joanne Doe / joannedoe) while matching abbreviated handles (nehagup -> Neha Gupta)
    assert email_finder_mod._matches_founder_identity("ann", "lee", "Joanne Doe", "joannedoe", "joanne") is False
    assert email_finder_mod._matches_founder_identity("ann", "lee", "Ann Smith", "annsmith", "ann.smith") is False
    assert email_finder_mod._matches_founder_identity("ann", "lee", "Ann Lee", "annlee", "ann") is True
    assert email_finder_mod._matches_founder_identity("karan", "vaidya", "sampark_inc", "composio-core", "karan.v") is True
    assert email_finder_mod._matches_founder_identity("neha", "gupta", "nehagup", "@keploy/sdk", "neha") is True

    # 3. Domain-keyed LRU+TTL cache reuses one HTTP fetch across varied founder names and stays bounded
    with email_finder_mod._LIVE_DISCOVERY_LOCK:
        email_finder_mod._LIVE_DISCOVERY_CACHE.clear()

    http_calls = {"count": 0}

    class _FakeResp:
        def __init__(self, payload) -> None:
            self.status_code = 200
            self._payload = payload
            self.extensions = {}

        def json(self):
            return self._payload

    class _CountingClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

        def get(self, url: str):
            http_calls["count"] += 1
            return _FakeResp(
                {
                    "maintainers": [
                        {"name": "sampark_inc", "email": "karan.v@composio.dev"},
                        {"name": "Utkarsh Dixit", "email": "utkarsh@composio.dev"},
                    ]
                }
            )

    monkeypatch.setattr(email_finder_mod, "_assert_public_routable_host", lambda host: {"93.184.216.34"})
    monkeypatch.setattr(email_finder_mod.httpx, "Client", _CountingClient)

    d1, s1, _ = email_finder_mod._discover_live_oss_emails("Ann Lee", "composio.dev")
    calls_after_first = http_calls["count"]
    assert calls_after_first >= 1
    assert all(d.evidence_tier != "Public Disclosed Contact" for d in d1)
    assert s1 == "inferred_from_team_oss"

    # Querying a real founder name on the same domain reuses cached HTTP records without extra network requests
    d2, s2, _ = email_finder_mod._discover_live_oss_emails("Karan Vaidya", "composio.dev")
    assert http_calls["count"] == calls_after_first
    assert s2 == "public_evidence"
    assert any(d.evidence_tier == "Public Disclosed Contact" and d.masked_email == "k***.v@composio.dev" for d in d2)

    # Bounded LRU eviction check
    with email_finder_mod._LIVE_DISCOVERY_LOCK:
        email_finder_mod._LIVE_DISCOVERY_CACHE.clear()
        orig_max = email_finder_mod._LIVE_DISCOVERY_CACHE_MAXSIZE
    monkeypatch.setattr(email_finder_mod, "_LIVE_DISCOVERY_CACHE_MAXSIZE", 2)
    for dom in ("composio.dev", "truefoundry.com", "portkey.ai"):
        email_finder_mod._discover_live_oss_emails("Test Person", dom)
    with email_finder_mod._LIVE_DISCOVERY_LOCK:
        assert len(email_finder_mod._LIVE_DISCOVERY_CACHE) <= 2


def test_matcher_omits_unverified_founder_bio_from_scoring(tmp_path: Path) -> None:
    import shutil

    # Clone startups.json to tmp_path and inject a fake rare token into founder.bio/education/past_companies/interests only
    tmp_startups = tmp_path / "startups.json"
    data = json.loads((ROOT_DIR / "data" / "indian_startups.json").read_text(encoding="utf-8"))
    target_row = next(r for r in data if r["id"] == "pixxel")
    target_row["founder"]["bio"] += " zzzunverifiedbiostring99"
    target_row["founder"]["education"] += " zzzunverifiededu99"
    target_row["founder"]["past_companies"].append("zzzunverifiedpastco99")
    target_row["founder"]["interests"].append("zzzunverifiedinterest99")
    tmp_startups.write_text(json.dumps(data), encoding="utf-8")

    matcher_unverified = HybridStartupMatcher(startups_path=tmp_startups, auto_download_embeddings=False, embedding_mode="tfidf")
    matcher_clean = HybridStartupMatcher(auto_download_embeddings=False, embedding_mode="tfidf")
    prof = UserProfile(
        id="p_bio_test",
        cv_text="Built backend APIs with zzzunverifiedbiostring99 zzzunverifiededu99 zzzunverifiedpastco99",
        shipped_answer="Worked with zzzunverifiedpastco99",
        interests_answer="Interested in zzzunverifiedinterest99",
        extracted=parse_profile_facts(
            "Candidate\nSkills: Python\nBuilt backends with zzzunverifiedbiostring99.",
            interests_answer="zzzunverifiedinterest99",
        ),
        created_at="2026-12-06T00:00:00Z",
    )
    r_mutated = {m.startup.id: (m.rank, m.match_score, m.score_breakdown) for m in matcher_unverified.rank(prof)}
    r_clean = {m.startup.id: (m.rank, m.match_score, m.score_breakdown) for m in matcher_clean.rank(prof)}
    assert r_mutated["pixxel"] == r_clean["pixxel"]


def test_check_hosted_health_asserts_embedding_mode_and_blind_eval_kappa(monkeypatch) -> None:
    import sys

    scripts_dir = str(ROOT_DIR / "backend" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import check_hosted_health as chh  # type: ignore
    import score_blind_eval as sbe  # type: ignore

    fake_health = {
        "status": "ok",
        "public_demo_mode": True,
        "smtp_self_enabled": False,
        "startups_count": 70,
        "deployed_commit": "abc1234",
        "embedding_mode": "tfidf-cosine",
    }
    monkeypatch.setattr(chh, "_request_json", lambda *args, **kwargs: (200, {}, fake_health))
    try:
        chh.check_health("https://example.test", expect_embedding_mode="all-MiniLM-L6-v2")
        assert False, "Expected embedding_mode mismatch AssertionError"
    except AssertionError as exc:
        assert "all-MiniLM-L6-v2" in str(exc)

    kappa_perfect = sbe.compute_cohens_kappa([1, 0, 1, 0], [1, 0, 1, 0])
    assert kappa_perfect == 1.0
    blind_res = sbe.evaluate_blind_annotations(
        {
            "ratings": [
                {"cv_id": "cv1", "startup_id": "s1", "rater_a": 2, "rater_b": 1, "model_rank": 1},
                {"cv_id": "cv1", "startup_id": "s2", "rater_a": 0, "rater_b": 0, "model_rank": 2},
            ]
        }
    )
    assert blind_res["cohens_kappa_binary"] == 1.0
    assert blind_res["cv_count"] == 1

    try:
        sbe.evaluate_blind_annotations(
            {
                "ratings": [
                    {"cv_id": "cv1", "startup_id": "s1", "rater_a": None, "rater_b": None, "model_rank": 1},
                ]
            }
        )
        assert False, "Expected ValueError for unfilled human ratings"
    except ValueError as exc:
        assert "Unfilled human annotation" in str(exc)


def test_export_blind_eval_packet_contains_unfilled_held_out_pairs(tmp_path) -> None:
    import sys

    scripts_dir = str(ROOT_DIR / "backend" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import export_blind_eval_packet as ebep  # type: ignore

    md_path = tmp_path / "packet.md"
    json_path = tmp_path / "template.json"
    payload = ebep.generate_blind_packet(packet_md_path=md_path, template_json_path=json_path)
    assert payload["human_rated_count"] == 0
    assert payload["status"] == "awaiting_independent_human_raters"
    assert payload["cv_count"] == 6
    assert payload["dataset_startup_count"] == 70
    assert len(payload["ratings"]) >= 30
    assert all(r["rater_a"] is None and r["rater_b"] is None for r in payload["ratings"])
    assert "awaiting_independent_human_raters" in md_path.read_text(encoding="utf-8")


def test_role_alias_isolation_devrev_oss_and_fintech_intent_ranking(monkeypatch, tmp_path: Path) -> None:
    import app.email_finder as email_finder_mod
    from app.cv_parser import parse_profile_facts
    from app.matcher import HybridStartupMatcher
    from app.schemas import UserProfile

    # 1. Generic role aliases (developers@, security@) must never promote founder patterns or actionable_email
    with email_finder_mod._LIVE_DISCOVERY_LOCK:
        email_finder_mod._LIVE_DISCOVERY_CACHE.clear()

    class _FakeResp:
        def __init__(self, status_code: int, payload=None, text: str = "") -> None:
            self.status_code = status_code
            self._payload = payload
            self.text = text
            self.extensions = {}

        def json(self):
            return self._payload

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            pass

        def get(self, url: str):
            if "pypi.org/pypi/cashfree-pg/json" in url:
                return _FakeResp(200, {"info": {"author": "Cashfree Payments", "author_email": "developers@cashfree.com"}})
            if "zomato.com/.well-known/security.txt" in url:
                return _FakeResp(200, text="Contact: mailto:security@zomato.com\n")
            if "api.github.com/repos/devrev/enterprise-bench/commits" in url:
                return _FakeResp(
                    200,
                    [
                        {
                            "html_url": "https://github.com/devrev/enterprise-bench/commit/abc1",
                            "author": {"login": "jhon"},
                            "commit": {"author": {"name": "Jhon Mark Acopiado", "email": "jhon.acopiado@devrev.ai"}},
                        }
                    ],
                )
            return _FakeResp(404, {})

    monkeypatch.setattr(email_finder_mod, "_assert_public_routable_host", lambda host: {"93.184.216.34"})
    monkeypatch.setattr(email_finder_mod, "lookup_domain_dns", lambda dom: {
        "mx_valid": True,
        "mx_hosts": ["aspmx.l.google.com"],
        "inferred_provider": "Google Workspace",
        "has_spf": True,
        "has_dmarc": True,
        "catch_all_risk": "High",
        "error_note": "",
    })
    monkeypatch.setattr(email_finder_mod, "lookup_public_mailto", lambda dom: [])
    monkeypatch.setattr(email_finder_mod.httpx, "Client", _FakeClient)

    cashfree_res = email_finder_mod.verify_email_pattern("Akash Sinha", "cashfree.com", run_live_dns=True)
    assert cashfree_res.discovery_status == "public_role_alias"
    assert cashfree_res.actionable_email == ""
    assert cashfree_res.live_discoveries[0].evidence_tier == "Public Role / Company Alias"
    assert cashfree_res.live_discoveries[0].candidate_pattern == "developers@cashfree.com"

    zomato_res = email_finder_mod.verify_email_pattern("Deepinder Goyal", "zomato.com", run_live_dns=True)
    assert zomato_res.discovery_status == "public_role_alias"
    assert zomato_res.actionable_email == ""
    assert any(d.disclosed_email == "security@zomato.com" for d in zomato_res.live_discoveries)

    devrev_res = email_finder_mod.verify_email_pattern("Dheeraj Pandey", "devrev.ai", run_live_dns=True)
    assert devrev_res.discovery_status == "inferred_from_team_oss"
    assert devrev_res.actionable_email == "dheeraj.pandey@devrev.ai"
    assert devrev_res.actionable_kind == "pattern_guess"

    # 2. Focused FinTech CV prioritizes FinTech startups regardless of MiniLM vs TF-IDF fallback
    matcher = HybridStartupMatcher(auto_download_embeddings=False)
    fintech_ids = {"setu", "cashfree", "razorpay", "zerodha", "paytm", "pine-labs", "mobikwik", "bharatpe"}
    fin_cv = (
        "Ananya Deshmukh\nMumbai\nBackend Engineer building UPI payment reconciliation, "
        "ledger workflows, KYC APIs with Go, Java, Python, PostgreSQL, REST APIs, Docker."
    )
    fin_shipped = "Shipped idempotent payout and UPI webhook reconciliation pipelines with PostgreSQL and Go."
    fin_interests = "Interested in FinTech infrastructure, payments, and API platforms in Mumbai or Bengaluru."
    prof_fin = UserProfile(
        id="p_fin_only",
        cv_text=fin_cv,
        shipped_answer=fin_shipped,
        interests_answer=fin_interests,
        extracted=parse_profile_facts(fin_cv, fin_shipped, fin_interests),
        created_at="2026-12-07T00:00:00Z",
    )
    fin_top5_ids = {m.startup.id for m in matcher.rank(prof_fin)[:5]}
    assert len(fin_top5_ids & fintech_ids) >= 4, f"Expected >=4 FinTech startups in Top 5, got {fin_top5_ids}"

    # 3. Sample 2 (mixed Observability + OSS + FinTech) lifts FinTech into Top 5 with MiniLM and Top 10 on TF-IDF fallback
    samples = json.loads((ROOT_DIR / "data" / "sample_profiles.json").read_text(encoding="utf-8"))
    s2 = samples[1]
    prof2 = UserProfile(
        id="p_s2",
        cv_text=s2["cv_text"],
        shipped_answer=s2["shipped_answer"],
        interests_answer=s2["interests_answer"],
        extracted=parse_profile_facts(s2["cv_text"], s2["shipped_answer"], s2["interests_answer"]),
        created_at="2026-12-07T00:00:00Z",
    )
    s2_ranked = matcher.rank(prof2)
    top5_ids = {m.startup.id for m in s2_ranked[:5]}
    top10_ids = {m.startup.id for m in s2_ranked[:10]}
    if matcher._embed_model is not None:
        assert len(top5_ids & fintech_ids) >= 2, f"Expected >=2 FinTech startups in Top 5 with MiniLM, got {top5_ids}"
    else:
        assert top5_ids & {"signoz", "last9"}, f"Expected observability in TF-IDF Top 5, got {top5_ids}"
        assert len(top10_ids & fintech_ids) >= 3, f"Expected >=3 FinTech startups in TF-IDF Top 10, got {top10_ids}"
