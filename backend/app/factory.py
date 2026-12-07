"""FastAPI application factory for ReachMap (no import-time database side effects)."""

from __future__ import annotations

from collections import defaultdict, deque
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
from typing import Optional
import uuid

from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx

from .config import DATA_DIR, FRONTEND_DIST_DIR, SAMPLE_PROFILES_PATH, Settings
from .cv_parser import extract_pdf_text, parse_profile_facts
from .db import Database, utc_now_iso
from .email_finder import OSS_SOURCE_SPECS, get_founder_email_research_sample, verify_email_pattern
from .email_generator import generate_cold_email, verify_draft_grounding
from .matcher import HybridStartupMatcher
from .schemas import (
    DraftCreateRequest,
    DraftUpdateRequest,
    EmailDraft,
    EmailVerifyRequest,
    EmailVerifyResult,
    ExtractedFacts,
    MatchedStartup,
    MatchRequest,
    OutreachItem,
    OutreachUpdateRequest,
    TestSendRequest,
    UserProfile,
    UserProfileCreate,
)
from .sender import build_eml_preview, send_via_smtp_self

SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
PDF_CHUNK_BYTES = 64 * 1024


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter with stale-key eviction."""

    def __init__(self, max_requests: int, window_sec: int, max_keys: int = 4096) -> None:
        self.max_requests = max_requests
        self.window_sec = window_sec
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _evict_expired(self, cutoff: float) -> None:
        stale = []
        for k, q in self._hits.items():
            while q and q[0] < cutoff:
                q.popleft()
            if not q:
                stale.append(k)
        for k in stale:
            del self._hits[k]
        while len(self._hits) > self.max_keys:
            oldest_key = next(iter(self._hits))
            del self._hits[oldest_key]

    def check(self, key: str) -> None:
        if self.max_requests <= 0 or self.window_sec <= 0:
            return
        now = time.monotonic()
        cutoff = now - self.window_sec
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=429,
                    detail="Rate limit exceeded. Please wait a minute and retry.",
                )
            q.append(now)
            if len(self._hits) > self.max_keys // 2:
                self._evict_expired(cutoff)


def _extract_client_ip(request: Request, trust_proxy_headers: bool = False) -> str:
    if trust_proxy_headers:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            proxy_appended = xff.split(",")[-1].strip()
            try:
                ipaddress.ip_address(proxy_appended)
                return proxy_appended
            except ValueError:
                pass
    return request.client.host if request.client and request.client.host else "unknown"


def _require_session_id(
    x_reachmap_session: Optional[str] = Header(default=None, alias="X-ReachMap-Session"),
) -> str:
    if not x_reachmap_session or not SESSION_ID_RE.match(x_reachmap_session):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid X-ReachMap-Session header (requires 16-128 URL-safe chars).",
        )
    return x_reachmap_session


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    cfg = settings or Settings.from_env()
    db = Database(cfg.db_path, profile_ttl_hours=cfg.profile_ttl_hours)
    db.purge_expired_profiles(cfg.profile_ttl_hours)

    matcher = HybridStartupMatcher(
        auto_download_embeddings=cfg.auto_download_embeddings,
        embedding_mode=cfg.embedding_mode,
    )
    blocked_domains = {s.domain.lower() for s in matcher.startups}
    limiter = SlidingWindowLimiter(cfg.rate_limit_max_requests, cfg.rate_limit_window_sec)

    app = FastAPI(
        title="ReachMap API",
        description="Zero-API-key AI startup cold-outreach & matching engine for Indian startups.",
        version="1.2.0",
    )

    raw_cors = os.getenv("REACHMAP_CORS_ORIGINS", "").strip()
    allowed_origins = (
        [o.strip() for o in raw_cors.split(",") if o.strip()]
        if raw_cors
        else [
            "https://vatsal-reachmap.13-205-173-135.sslip.io",
            "http://localhost:7860",
            "http://127.0.0.1:7860",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def enforce_max_upload_content_length(request: Request, call_next):
        max_envelope = cfg.max_pdf_bytes + 512 * 1024
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > max_envelope:
            return JSONResponse(
                status_code=413,
                content={
                    "detail": f"Request body exceeds {cfg.max_pdf_bytes // (1024 * 1024)} MB upload envelope limit."
                },
            )
        return await call_next(request)

    def _enforce_rate_limits(bucket: str, request: Request, session_id: str) -> None:
        client_ip = _extract_client_ip(request, cfg.trust_proxy_headers)
        limiter.check(f"{bucket}:ip:{client_ip}")
        if session_id:
            limiter.check(f"{bucket}:sess:{session_id}")

    def _check_ollama() -> bool:
        try:
            with httpx.Client(timeout=0.8) as client:
                r = client.get(f"{cfg.ollama_base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False

    smtp_self_enabled = bool(
        not cfg.public_demo_mode
        and cfg.allow_smtp_self
        and cfg.smtp_host
        and cfg.smtp_user
        and cfg.smtp_password
        and cfg.test_recipient_allowlist
    )

    def _resolve_deployed_commit() -> str:
        env_sha = os.getenv("REACHMAP_GIT_SHA", "").strip()
        if env_sha and env_sha != "unknown":
            return env_sha[:12]
        try:
            repo_root = Path(__file__).resolve().parents[2]
            if (repo_root / ".git").exists():
                out = subprocess.check_output(
                    ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
                    timeout=1.0,
                    stderr=subprocess.DEVNULL,
                )
                return out.decode("utf-8", errors="ignore").strip()[:12] or "unknown"
        except Exception:
            pass
        return "unknown"

    deployed_commit = _resolve_deployed_commit()

    def _compute_data_scope() -> dict:
        total = len(matcher.startups)
        with_sources = [s for s in matcher.startups if s.field_sources]
        all_four = sum(
            1
            for s in with_sources
            if len(s.field_sources) == 4
            and all((s.field_checks or {}).get(k) == "html_tokens_screened" for k in s.field_sources)
        )
        founder_coloc = sum(
            1 for s in with_sources if (s.field_checks or {}).get("founder") == "html_tokens_screened"
        )
        human_reviewed = 0
        audit_file = DATA_DIR / "source_content_audit.json"
        if audit_file.exists():
            try:
                human_reviewed = int(json.loads(audit_file.read_text(encoding="utf-8")).get("human_reviewed_count", 0))
            except Exception:
                human_reviewed = 0
        oss_domains = sorted(d for d in OSS_SOURCE_SPECS if d in blocked_domains)
        city_counts: dict[str, int] = {}
        for s in matcher.startups:
            city_counts[s.hq_city] = city_counts.get(s.hq_city, 0) + 1
        blr_count = city_counts.get("Bengaluru", 0)
        return {
            "total_startups": total,
            "records_with_field_sources": len(with_sources),
            "all_four_fields_screened": all_four,
            "founder_role_colocated": founder_coloc,
            "records_url_only": total - len(with_sources),
            "human_reviewed_count": human_reviewed,
            "city_counts": dict(sorted(city_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "bengaluru_share_pct": round((100.0 * blr_count / total), 1) if total else 0.0,
            "oss_indexed_count": len(oss_domains),
            "oss_indexed_domains": oss_domains,
            "live_site_discovery_domains_count": total,
            "pattern_dns_only_count": total - len(oss_domains),
        }

    data_scope = _compute_data_scope()

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "deployed_commit": deployed_commit,
            "startups_count": len(matcher.startups),
            "embedding_mode": "all-MiniLM-L6-v2" if matcher._embed_model is not None else "tfidf-cosine",
            "ollama_reachable": _check_ollama(),
            "ollama_experimental": True,
            "ollama_status_note": (
                "Endpoint checked via /api/tags only (experimental on CPU; draft generation automatically "
                "falls back to deterministic grounded-nlg template on timeout or validation failure)."
            ),
            "ollama_model": cfg.ollama_model,
            "public_demo_mode": cfg.public_demo_mode,
            "smtp_self_enabled": smtp_self_enabled,
            "profile_ttl_hours": cfg.profile_ttl_hours,
            "data_scope": data_scope,
        }

    @app.get("/api/sample-profiles")
    def get_sample_profiles() -> list[dict]:
        if not SAMPLE_PROFILES_PATH.exists():
            return []
        return json.loads(Path(SAMPLE_PROFILES_PATH).read_text(encoding="utf-8"))

    @app.get("/api/startups")
    def get_startups() -> dict:
        cities = sorted({s.hq_city for s in matcher.startups})
        stages = sorted({s.stage for s in matcher.startups})
        sectors = sorted({s.sector for s in matcher.startups})
        return {
            "count": len(matcher.startups),
            "cities": cities,
            "stages": stages,
            "sectors": sectors,
            "items": [s.model_dump() for s in matcher.startups],
        }

    @app.post("/api/profile/parse-pdf")
    async def parse_pdf(
        request: Request,
        file: UploadFile = File(...),
        session_id: str = Depends(_require_session_id),
    ) -> dict:
        _enforce_rate_limits("parse_pdf", request, session_id)
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Please upload a valid .pdf resume file.")

        chunks: list[bytes] = []
        total_bytes = 0
        while True:
            chunk = await file.read(PDF_CHUNK_BYTES)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > cfg.max_pdf_bytes:
                await file.close()
                raise HTTPException(
                    status_code=413,
                    detail=f"PDF exceeds {cfg.max_pdf_bytes // (1024 * 1024)} MB size limit.",
                )
            chunks.append(chunk)

        raw = b"".join(chunks)
        try:
            text = extract_pdf_text(raw)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        extracted = parse_profile_facts(text)
        return {"filename": file.filename, "cv_text": text, "extracted": extracted.model_dump()}

    @app.post("/api/profile", response_model=UserProfile)
    def create_profile(
        payload: UserProfileCreate,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> UserProfile:
        _enforce_rate_limits("create_profile", request, session_id)
        db.purge_expired_profiles(cfg.profile_ttl_hours)
        if not payload.cv_text.strip() and not payload.shipped_answer.strip() and not payload.interests_answer.strip():
            raise HTTPException(status_code=400, detail="Please provide your CV text or answer at least one question.")
        extracted = payload.extracted or parse_profile_facts(
            cv_text=payload.cv_text,
            shipped_answer=payload.shipped_answer,
            interests_answer=payload.interests_answer,
            target_locations=payload.target_locations,
        )
        return db.save_profile(
            cv_text=payload.cv_text,
            shipped_answer=payload.shipped_answer,
            interests_answer=payload.interests_answer,
            extracted=extracted,
            session_id=session_id,
        )

    @app.get("/api/profile/latest", response_model=Optional[UserProfile])
    def get_latest_profile(session_id: str = Depends(_require_session_id)) -> Optional[UserProfile]:
        return db.get_latest_profile(session_id=session_id)

    @app.put("/api/profile/{profile_id}", response_model=UserProfile)
    def update_profile(
        profile_id: str,
        extracted: ExtractedFacts,
        session_id: str = Depends(_require_session_id),
    ) -> UserProfile:
        updated = db.update_profile_extracted(profile_id, extracted, session_id=session_id)
        if not updated:
            raise HTTPException(status_code=404, detail="Profile not found.")
        return updated

    @app.delete("/api/profile/{profile_id}")
    def delete_profile(
        profile_id: str,
        session_id: str = Depends(_require_session_id),
    ) -> dict:
        deleted = db.delete_profile(profile_id, session_id=session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Profile not found.")
        return {"deleted": True, "id": profile_id}

    @app.delete("/api/session")
    def delete_session(session_id: str = Depends(_require_session_id)) -> dict:
        """Delete all profiles, drafts, saved startups, and outreach items owned by this browser session."""
        return db.delete_session_data(session_id=session_id)

    @app.post("/api/matches", response_model=list[MatchedStartup])
    def rank_matches(
        payload: MatchRequest,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> list[MatchedStartup]:
        _enforce_rate_limits("matches", request, session_id)
        profile = db.get_profile(payload.profile_id, session_id=session_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found.")
        saved_ids = db.list_saved_startup_ids(payload.profile_id, session_id=session_id)
        return matcher.rank(
            profile=profile,
            search=payload.search,
            city=payload.city,
            stage=payload.stage,
            sector=payload.sector,
            remote_only=payload.remote_only,
            saved_ids=saved_ids,
        )

    @app.post("/api/startups/{startup_id}/save")
    def toggle_save(
        startup_id: str,
        profile_id: str = Query(...),
        session_id: str = Depends(_require_session_id),
    ) -> dict:
        if startup_id not in matcher.by_id:
            raise HTTPException(status_code=404, detail="Startup not found.")
        saved = db.toggle_saved_startup(profile_id, startup_id, session_id=session_id)
        if saved is None:
            raise HTTPException(status_code=404, detail="Profile not found.")
        return {"startup_id": startup_id, "saved": saved}

    @app.get("/api/email/research-sample")
    def get_email_research_sample() -> dict:
        return get_founder_email_research_sample()

    @app.post("/api/email/verify-pattern", response_model=EmailVerifyResult)
    def verify_pattern(
        payload: EmailVerifyRequest,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> EmailVerifyResult:
        _enforce_rate_limits("verify_pattern", request, session_id)
        try:
            return verify_email_pattern(
                founder_name=payload.founder_name,
                domain=payload.domain,
                run_live_dns=payload.run_live_dns,
                allowed_live_domains=blocked_domains,
                probe_smtp_rcpt=payload.probe_smtp_rcpt,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/drafts/generate", response_model=list[EmailDraft])
    def generate_drafts(
        payload: DraftCreateRequest,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> list[EmailDraft]:
        _enforce_rate_limits("generate_drafts", request, session_id)
        profile = db.get_profile(payload.profile_id, session_id=session_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found.")
        if not payload.startup_ids:
            raise HTTPException(status_code=400, detail="Select at least one founder/startup.")

        ranked = {m.startup.id: m for m in matcher.rank(profile=profile)}
        endpoint_up = _check_ollama() if payload.use_ollama else False
        ollama_up = payload.use_ollama and endpoint_up
        created: list[EmailDraft] = []

        for sid in payload.startup_ids:
            match = ranked.get(sid)
            if not match:
                continue
            draft = generate_cold_email(
                profile=profile,
                match=match,
                angle=payload.angle,
                use_ollama=ollama_up,
                ollama_base_url=cfg.ollama_base_url,
                ollama_model=cfg.ollama_model,
            )
            if payload.use_ollama and not endpoint_up:
                draft.grounding.ollama_attempted = True
                draft.grounding.fallback_reason = "ollama_endpoint_unreachable"
            saved = db.upsert_draft(draft, session_id=session_id)
            created.append(saved)
        return created

    @app.get("/api/drafts", response_model=list[EmailDraft])
    def list_drafts(
        profile_id: Optional[str] = Query(None),
        session_id: str = Depends(_require_session_id),
    ) -> list[EmailDraft]:
        return db.list_drafts(session_id=session_id, profile_id=profile_id)

    @app.put("/api/drafts/{draft_id}", response_model=EmailDraft)
    def update_draft(
        draft_id: str,
        payload: DraftUpdateRequest,
        session_id: str = Depends(_require_session_id),
    ) -> EmailDraft:
        existing = db.get_draft(draft_id, session_id=session_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Draft not found.")
        profile = db.get_profile(payload.profile_id or existing.profile_id, session_id=session_id)
        startup = matcher.by_id.get(existing.startup_id)
        if not profile or not startup:
            raise HTTPException(status_code=404, detail="Associated profile or startup missing.")

        grounding = verify_draft_grounding(
            subject=payload.subject,
            body=payload.body,
            profile=profile,
            startup=startup,
            hook_sentence=existing.grounding.hook_sentence,
        )
        updated = db.update_draft(
            draft_id=draft_id,
            session_id=session_id,
            subject=payload.subject,
            body=payload.body,
            grounding=grounding,
            angle=payload.angle,
        )
        assert updated is not None
        return updated

    @app.delete("/api/drafts/{draft_id}")
    def delete_draft(
        draft_id: str,
        session_id: str = Depends(_require_session_id),
    ) -> dict:
        deleted = db.delete_draft(draft_id, session_id=session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Draft not found.")
        return {"deleted": True, "id": draft_id}

    @app.post("/api/outreach/send", response_model=OutreachItem)
    def send_test_email(
        payload: TestSendRequest,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> OutreachItem:
        _enforce_rate_limits("outreach_send", request, session_id)
        draft = db.get_draft(payload.draft_id, session_id=session_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found.")
        profile = db.get_profile(draft.profile_id, session_id=session_id)
        match_score = 0
        if profile:
            for m in matcher.rank(profile):
                if m.startup.id == draft.startup_id:
                    match_score = m.match_score
                    break

        if payload.mode == "smtp_self":
            try:
                safe_to = send_via_smtp_self(
                    draft=draft,
                    recipient=payload.test_recipient_email,
                    blocked_startup_domains=blocked_domains,
                    settings=cfg,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(status_code=502, detail=f"SMTP test send failed: {exc}") from exc

            channel = "SMTP Self-Test"
            recipient_display = safe_to
        else:
            recipient_display = (
                payload.test_recipient_email.strip()
                if payload.test_recipient_email.strip()
                else f"Test Preview ({draft.masked_recipient})"
            )
            channel = "Simulated Outbox"

        eml = build_eml_preview(draft, recipient_display)
        return db.record_outreach(
            draft=draft,
            session_id=session_id,
            match_score=match_score,
            channel=channel,
            recipient_display=recipient_display,
            status="test_sent",
            eml_preview=eml,
        )

    @app.get("/api/outreach", response_model=list[OutreachItem])
    def list_outreach(
        profile_id: Optional[str] = Query(None),
        session_id: str = Depends(_require_session_id),
    ) -> list[OutreachItem]:
        return db.list_outreach(session_id=session_id, profile_id=profile_id)

    @app.patch("/api/outreach/{outreach_id}", response_model=OutreachItem)
    def update_outreach(
        outreach_id: str,
        payload: OutreachUpdateRequest,
        session_id: str = Depends(_require_session_id),
    ) -> OutreachItem:
        updated = db.update_outreach(
            outreach_id, session_id=session_id, status=payload.status, notes=payload.notes
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Outreach record not found.")
        return updated

    @app.post("/api/outreach/{outreach_id}/follow-up", response_model=EmailDraft)
    def create_follow_up_draft(
        outreach_id: str,
        request: Request,
        session_id: str = Depends(_require_session_id),
    ) -> EmailDraft:
        _enforce_rate_limits("follow_up", request, session_id)
        target = db.get_outreach(outreach_id, session_id=session_id)
        if not target:
            raise HTTPException(status_code=404, detail="Outreach record not found.")
        parent_draft = db.get_draft(target.draft_id, session_id=session_id)
        if not parent_draft:
            raise HTTPException(status_code=404, detail="Original draft not found.")
        profile = db.get_profile(parent_draft.profile_id, session_id=session_id)
        startup = matcher.by_id.get(target.startup_id)
        if not profile or not startup:
            raise HTTPException(status_code=404, detail="Associated profile or startup missing.")

        first_name = target.founder_name.split()[0]
        user_name = profile.extracted.name or "Candidate"
        if target.channel == "SMTP Self-Test":
            subject = f"Re: {target.subject}"
            body = (
                f"Hi {first_name},\n\n"
                f"Following up briefly on my note regarding {target.company}. "
                f"If you have 15 minutes over the next week or two, I'd be glad to connect.\n\n"
                f"Best,\n{user_name}"
            )
            gen_mode = "follow-up-composer"
        else:
            subject = f"[Simulated Follow-Up Template] {target.subject}"
            body = (
                f"Hi {first_name},\n\n"
                f"[Template preview for Simulated Outbox record — no real email was sent earlier to {target.company}.] "
                f"Sharing a concise follow-up template regarding {target.company}; happy to connect for 15 minutes if relevant.\n\n"
                f"Best,\n{user_name}"
            )
            gen_mode = "follow-up-template (simulated)"
        grounding = verify_draft_grounding(subject, body, profile, startup)
        now = utc_now_iso()
        follow_up = EmailDraft(
            id=f"drf_{uuid.uuid4().hex[:10]}",
            profile_id=parent_draft.profile_id,
            startup_id=target.startup_id,
            company=target.company,
            founder_name=target.founder_name,
            founder_role=target.founder_role,
            masked_recipient=parent_draft.masked_recipient,
            angle=parent_draft.angle,
            subject=subject,
            body=body,
            generator_mode=gen_mode,
            grounding=grounding,
            status="drafted",
            created_at=now,
            updated_at=now,
        )
        return db.upsert_draft(follow_up, session_id=session_id)

    # Serve built Vite SPA in production / Docker
    if FRONTEND_DIST_DIR.exists():
        assets_dir = FRONTEND_DIST_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API route not found.")
            candidate = FRONTEND_DIST_DIR / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            index_path = FRONTEND_DIST_DIR / "index.html"
            html = index_path.read_text(encoding="utf-8")
            meta_tag = f'<meta name="reachmap-commit" content="{deployed_commit}" />'
            noscript_tag = (
                f'<noscript data-deployed-commit="{deployed_commit}">'
                f"ReachMap deployed commit: {deployed_commit} (health JSON: /api/health)</noscript>"
            )
            html = html.replace("</head>", f"  {meta_tag}\n  </head>", 1).replace(
                "</body>", f"    {noscript_tag}\n  </body>", 1
            )
            return HTMLResponse(content=html, headers={"X-ReachMap-Commit": deployed_commit})

    return app
