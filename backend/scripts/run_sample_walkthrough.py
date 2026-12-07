"""Reproducible synthetic-sample walkthrough demonstrating ReachMap end-to-end.

Runs against an isolated temporary SQLite database and generates WALKTHROUGH_SYNTHETIC_SAMPLE.md
showing exact parsed facts, ranked startups, live DNS/MX output, generated draft,
skill & metric check, and simulated test-send output.
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import SAMPLE_PROFILES_PATH, Settings  # noqa: E402
from app.factory import create_app  # noqa: E402


OUT_PATH = ROOT_DIR / "WALKTHROUGH_SYNTHETIC_SAMPLE.md"
WALKTHROUGH_SESSION = "walkthrough_session_2026_demo"


async def _execute_walkthrough_api(app, candidate: dict) -> dict:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("198.51.100.1", 12345)),
        base_url="http://testserver",
        headers={"X-ReachMap-Session": WALKTHROUGH_SESSION},
    ) as client:
        health = (await client.get("/api/health")).json()
        prof = (
            await client.post(
                "/api/profile",
                json={
                    "cv_text": candidate["cv_text"],
                    "shipped_answer": candidate["shipped_answer"],
                    "interests_answer": candidate["interests_answer"],
                },
            )
        ).json()
        matches = (await client.post("/api/matches", json={"profile_id": prof["id"]})).json()
        top_match = matches[0]
        startup = top_match["startup"]
        founder = startup["founder"]
        verify = (
            await client.post(
                "/api/email/verify-pattern",
                json={
                    "founder_name": founder["name"],
                    "domain": startup["domain"],
                    "run_live_dns": True,
                },
            )
        ).json()
        draft = (
            await client.post(
                "/api/drafts/generate",
                json={
                    "profile_id": prof["id"],
                    "startup_ids": [startup["id"]],
                    "angle": "founder_chat",
                    "use_ollama": False,
                },
            )
        ).json()[0]
        sent = (
            await client.post(
                "/api/outreach/send",
                json={
                    "draft_id": draft["id"],
                    "mode": "simulated",
                    "test_recipient_email": "demo.preview@example.invalid",
                },
            )
        ).json()
    return {
        "health": health,
        "prof": prof,
        "matches": matches,
        "top_match": top_match,
        "startup": startup,
        "founder": founder,
        "verify": verify,
        "draft": draft,
        "sent": sent,
    }


def run_walkthrough() -> None:
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    candidate = samples[0]

    with tempfile.TemporaryDirectory() as tmpdir:
        cfg = Settings(
            db_path=Path(tmpdir) / "walkthrough.db",
            ollama_base_url="http://127.0.0.1:19999",
            ollama_model="mistral:latest",
            smtp_host="",
            smtp_port=587,
            smtp_user="",
            smtp_password="",
            test_recipient_allowlist=(),
        )
        res = asyncio.run(_execute_walkthrough_api(create_app(cfg), candidate))
        health = res["health"]
        prof = res["prof"]
        matches = res["matches"]
        top_match = res["top_match"]
        startup = res["startup"]
        founder = res["founder"]
        verify = res["verify"]
        draft = res["draft"]
        sent = res["sent"]

        top5_rows = "\n".join(
            f"| #{m['rank']} | {m['match_score']} | {m['startup']['founder']['name']} ({m['startup']['founder']['role']}) | "
            f"{m['startup']['company']} (`{m['startup']['domain']}`) | {', '.join(m['connection_pills'])} | {m['match_reason']} |"
            for m in matches[:5]
        )

        source_links = ", ".join(f"[{u}]({u})" for u in startup.get("source_urls", []))
        field_src_lines = "\n".join(
            f"  - `{field}`: " + ", ".join(f"[{u}]({u})" for u in urls)
            for field, urls in (startup.get("field_sources") or {}).items()
        )
        patterns = ", ".join(f"`{c['masked_example']}` (`{c['pattern']}`)" for c in verify["candidates"][:3])

        md = f"""# ReachMap — Reproducible End-to-End Synthetic Sample Walkthrough

> Generated automatically by [`backend/scripts/run_sample_walkthrough.py`](backend/scripts/run_sample_walkthrough.py) against an isolated temporary SQLite DB (`create_app` imported from `app.factory` using threadless `httpx.ASGITransport`).
> Scope Note: Single-fixture demonstration on `sample_profiles[0]`, not a cross-CV ranking benchmark. In this verified run, ranking uses local semantic embeddings (`{health['embedding_mode']}`) + `BM25` (RRF $k=60$), while email drafting uses deterministic rule-based synthesis (`{draft['generator_mode']}`) rather than a live LLM call.
> Startup count: **{health['startups_count']}** curated Indian startups.

---

## 1. Candidate Input & Extracted Facts ("What ReachMap Read")

- **Sample Profile:** {candidate['label']}
- **Parsed Name & Location:** {prof['extracted']['name']} ({prof['extracted']['location']})
- **Education:** {', '.join(prof['extracted']['education'])}
- **Companies / Experience:** {', '.join(prof['extracted']['companies'])}
- **Projects:** {', '.join(prof['extracted']['projects'])}
- **Skills Extracted ({len(prof['extracted']['skills'])}):** {', '.join(prof['extracted']['skills'][:16])}
- **Detected Answer Highlights:** {', '.join(s['text'] for s in prof['extracted']['highlighted_spans'][:10])}

---

## 2. Top 5 Ranked Indian Startup Founders (Pool-Relative Prototype Index 56–97)

| Rank | Pool Index | Founder | Startup | Connection Pills | Concrete Match Reason |
|---|---|---|---|---|---|
{top5_rows}

*(Important: Pool Index values normalize across the current {health['startups_count']}-company curated set and are not calibrated probabilities of hiring fit.)*

---

## 3. Selected #1 Startup & Per-Field Auditable Citations

- **Startup:** {startup['company']} ({startup['stage']}, {startup['hq_city']})
- **Founder:** {founder['name']} — {founder['role']} ({founder['education']})
- **Why Relevant:** {top_match['match_reason']}
- **RRF Breakdown:** Semantic `{top_match['score_breakdown']['semantic_score']}` · BM25 `{top_match['score_breakdown']['lexical_bm25_score']}` · Affinity `{top_match['score_breakdown']['affinity_score']}`
- **Audited Public Sources ({startup.get('last_verified') or startup.get('last_checked')}):** {source_links}
- **Per-Field Evidence Mapping:**
{field_src_lines or '  - (none)'}

---

## 4. Email Pattern Heuristics & What Live DNS Can vs. Cannot Confirm

- **Candidate Patterns:** {patterns}
- **Live DNS Check (`{verify['domain']}`):**
  - `mx_valid`: `{verify['mx_valid']}` (`{', '.join(verify['mx_hosts'][:2])}`)
  - `inferred_provider`: `{verify['inferred_provider']}`
  - `has_spf`: `{verify['has_spf']}` · `has_dmarc`: `{verify['has_dmarc']}`
  - `recipient_accepted`: **`{verify['recipient_accepted']}`**
- **Verification Boundary:** {verify['verification_scope']}
- **Catch-all Note:** {verify['catch_all_risk']}

---

## 5. Generated Cold Email Draft & Skill/Number Checks

- **Generator Mode:** `{draft['generator_mode']}`
- **Subject:** `{draft['subject']}`
- **Check Status:** `{draft['grounding']['status']}` ({draft['grounding']['notes']})
- **Scope Note:** {draft['grounding']['scope_note']}
- **Matched Tokens Checked:** {', '.join(draft['grounding']['verified_claims'])}

```text
{draft['body']}
```

---

## 6. Safe Test Send & Outreach Tracker Result

- **Channel:** `{sent['channel']}` (`{sent['recipient_display']}`)
- **Tracker Status:** `{sent['status']}` (`days_since_sent = {sent['days_since_sent']}`)
- **Real founder email sent?** **No** (startup domains and subdomains are hard-blocked by `validate_safe_test_recipient`, and no resume attachment is claimed or sent).
"""
        OUT_PATH.write_text(md, encoding="utf-8")
        print(f"Wrote reproducible walkthrough -> {OUT_PATH}")


if __name__ == "__main__":
    run_walkthrough()
