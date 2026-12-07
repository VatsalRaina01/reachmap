"""Smoke-check a deployed or local containerized ReachMap instance."""

from __future__ import annotations

import argparse
import json
import urllib.request
import uuid


def _request_json(
    url: str,
    *,
    method: str = "GET",
    body: dict | None = None,
    session_id: str = "",
    timeout: int = 30,
) -> tuple[int, dict, dict]:
    headers = {"User-Agent": "ReachMapHealthCheck/1.1"}
    data = None
    if session_id:
        headers["X-ReachMap-Session"] = session_id
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return resp.status, dict(resp.headers), json.loads(raw)


def check_health(
    base_url: str,
    expect_commit: str = "",
    expect_embedding_mode: str = "",
    verify_rank: bool = False,
    verify_live_oss: bool = False,
) -> dict:
    base = base_url.rstrip("/")
    url = base + "/api/health"
    status, _headers, payload = _request_json(url, timeout=15)
    if status != 200:
        raise SystemExit(f"Unexpected HTTP status {status} from {url}")

    assert payload.get("status") == "ok", f"Bad status: {payload}"
    assert payload.get("public_demo_mode") is True, f"public_demo_mode must be True: {payload}"
    assert payload.get("smtp_self_enabled") is False, f"smtp_self_enabled must be False: {payload}"
    startups_count = payload.get("startups_count")
    assert isinstance(startups_count, int) and startups_count >= 50, (
        f"Expected >= 50 startups: {payload}"
    )
    if expect_commit:
        actual = str(payload.get("deployed_commit", ""))
        assert actual and actual != "unknown" and (
            actual.startswith(expect_commit) or expect_commit.startswith(actual)
        ), f"Deployed commit mismatch: expected {expect_commit!r}, got {actual!r}"
        root_req = urllib.request.Request(base + "/", headers={"User-Agent": "ReachMapHealthCheck/1.1"})
        with urllib.request.urlopen(root_req, timeout=15) as root_resp:
            header_commit = root_resp.headers.get("X-ReachMap-Commit", "")
            root_html = root_resp.read().decode("utf-8", errors="ignore")
        assert header_commit.startswith(expect_commit) or expect_commit.startswith(header_commit), (
            f"SSR header X-ReachMap-Commit mismatch: expected {expect_commit!r}, got {header_commit!r}"
        )
        assert f'content="{header_commit}"' in root_html, "Missing <meta name='reachmap-commit'> in root HTML"

    if expect_embedding_mode:
        actual_mode = str(payload.get("embedding_mode", ""))
        assert actual_mode == expect_embedding_mode, (
            f"Embedding mode mismatch: expected {expect_embedding_mode!r}, got {actual_mode!r}"
        )

    if verify_rank:
        session_id = f"health-smoke-{uuid.uuid4().hex[:12]}"
        try:
            _st, _h, prof = _request_json(
                base + "/api/profile",
                method="POST",
                session_id=session_id,
                body={
                    "cv_text": "Python, TypeScript, FastAPI, React.js, Docker, LLM Evals, Bengaluru.",
                    "shipped_answer": "Built an AI agent evaluation pipeline using Python and FastAPI.",
                    "interests_answer": "Developer tools and AI infrastructure in Bengaluru.",
                },
            )
            profile_id = prof.get("id")
            assert profile_id, f"Profile creation failed: {prof}"
            _st, _h, matches = _request_json(
                base + "/api/matches",
                method="POST",
                session_id=session_id,
                body={"profile_id": profile_id},
            )
            assert isinstance(matches, list) and len(matches) == startups_count, (
                f"Expected {startups_count} ranked matches, got {len(matches) if isinstance(matches, list) else type(matches)}"
            )
            top_sem = float((matches[0].get("score_breakdown") or {}).get("semantic_score", 0.0))
            assert top_sem > 0, f"Expected non-zero semantic_score from matcher, got {top_sem}"
            payload["rank_smoke"] = {
                "embedding_mode": payload.get("embedding_mode"),
                "matches_count": len(matches),
                "top_company": (matches[0].get("startup") or {}).get("company"),
                "top_semantic_score": top_sem,
            }
        finally:
            try:
                _request_json(base + "/api/session", method="DELETE", session_id=session_id, timeout=10)
            except Exception:
                pass

    if verify_live_oss:
        session_id = f"health-oss-{uuid.uuid4().hex[:12]}"
        _st, _h, oss = _request_json(
            base + "/api/email/verify-pattern",
            method="POST",
            session_id=session_id,
            timeout=30,
            body={
                "founder_name": "Abhishek Choudhary",
                "domain": "truefoundry.com",
                "check_live_dns": True,
                "probe_smtp_rcpt": False,
            },
        )
        assert oss.get("actionable_email") == "abhishek@truefoundry.com", (
            f"Live OSS email mismatch for truefoundry.com: {oss.get('actionable_email')!r}"
        )
        assert oss.get("actionable_kind") == "public_disclosed", (
            f"Expected public_disclosed kind, got {oss.get('actionable_kind')!r}"
        )
        payload["live_oss_smoke"] = {
            "actionable_email": oss.get("actionable_email"),
            "actionable_kind": oss.get("actionable_kind"),
            "discovery_count": len(oss.get("live_discoveries") or []),
        }

    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify hosted or container ReachMap instance")
    parser.add_argument("url", nargs="?", default="https://vatsal-reachmap.13-205-173-135.sslip.io")
    parser.add_argument("--expect-commit", default="", help="Expected git commit SHA prefix")
    parser.add_argument(
        "--expect-embedding-mode",
        default="",
        help="Expected embedding_mode (e.g., all-MiniLM-L6-v2)",
    )
    parser.add_argument(
        "--verify-rank",
        action="store_true",
        help="Create a temporary synthetic profile, verify POST /api/matches returns all curated startups, and clean up",
    )
    parser.add_argument(
        "--verify-live-oss",
        action="store_true",
        help="Run a live unmocked PyPI/OSS check against truefoundry.com (for manual/scheduled smoke)",
    )
    args = parser.parse_args()
    result = check_health(
        args.url,
        expect_commit=args.expect_commit.strip(),
        expect_embedding_mode=args.expect_embedding_mode.strip(),
        verify_rank=args.verify_rank,
        verify_live_oss=args.verify_live_oss,
    )
    print(json.dumps(result, indent=2))
