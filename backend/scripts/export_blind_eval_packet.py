"""Generate a held-out blind human evaluation packet (markdown + unfilled JSON template).

Produces 6 anonymized held-out candidate CVs (disjoint from sample_profiles.json and
evaluate_ranking_profiles.py fixtures) alongside hash-shuffled pooled recommendations from
Hybrid MiniLM and TF-IDF so two independent human raters can score relevance without
knowing which ranker or rank produced each suggestion.

Intentionally outputs `rater_a: null` and `rater_b: null` (`human_rated_count = 0`);
human reviewers must fill the template before running `backend/scripts/score_blind_eval.py`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.cv_parser import parse_profile_facts  # noqa: E402
from app.matcher import HybridStartupMatcher  # noqa: E402
from app.schemas import UserProfile  # noqa: E402

DEFAULT_PACKET_MD = ROOT_DIR / "BLIND_EVAL_PACKET.md"
DEFAULT_TEMPLATE_JSON = ROOT_DIR / "data" / "blind_eval_template.json"


HELD_OUT_CVS: list[dict[str, str]] = [
    {
        "cv_id": "blind_cv_01",
        "title": "LLM Observability & Evaluation Intern (Bengaluru)",
        "cv_text": (
            "Aarav Kulkarni\nBengaluru\nB.Tech Computer Science\n"
            "Built automated prompt regression harness, semantic faithfulness metrics, RAG tracer, "
            "Python, FastAPI, LangChain, TypeScript, React, PostgreSQL."
        ),
        "shipped": "Shipped multi-turn agent trace evaluator and RAG latency profiler.",
        "interests": "AI developer tools, LLM reliability, early-stage teams in Bengaluru.",
    },
    {
        "cv_id": "blind_cv_02",
        "title": "UPI & Lending Ledger Backend Engineer (Bengaluru)",
        "cv_text": (
            "Divya Nair\nBengaluru\n2 years experience in FinTech payments\n"
            "Designed idempotent UPI webhook reconciliation, KYC onboarding workflows, payment gateway "
            "settlements, Go, Java, PostgreSQL, Kafka, Redis."
        ),
        "shipped": "Led merchant payout reconciliation handling 120k daily UPI transactions.",
        "interests": "FinTech infrastructure, payments, wealth or credit platforms in Bengaluru.",
    },
    {
        "cv_id": "blind_cv_03",
        "title": "Open-Source Workflow & Self-Hosted Tooling Engineer (Hyderabad / Remote)",
        "cv_text": (
            "Karthik Reddy\nHyderabad\nFull-Stack Open-Source Contributor\n"
            "Maintained Kanban issue tracker UI and internal workflow webhooks in TypeScript, React.js, "
            "Next.js, Node.js, PostgreSQL, Docker."
        ),
        "shipped": "Built self-hosted drag-and-drop project sprint board and webhook automations.",
        "interests": "Open-source engineering productivity, remote-friendly product startups.",
    },
    {
        "cv_id": "blind_cv_04",
        "title": "Cloud Backup, Kubernetes & SOC2 Infrastructure Engineer (Pune)",
        "cv_text": (
            "Sneha Joshi\nPune\nSite Reliability & Security Engineer\n"
            "Implemented encrypted S3/Kubernetes snapshot pipelines, SOC2 evidence collectors, IAM policy "
            "checks, Go, Python, Kubernetes, Docker, PostgreSQL."
        ),
        "shipped": "Automated cross-region Kubernetes backup verification and SOC2 audit controls.",
        "interests": "Cloud security, enterprise data resilience, observability startups.",
    },
    {
        "cv_id": "blind_cv_05",
        "title": "Enterprise Voice Bot & Contact Center ML Engineer (Chennai / Bengaluru)",
        "cv_text": (
            "Vikram Sundaram\nChennai\nML Systems Engineer\n"
            "Trained ASR barge-in detection and multilingual call-center voice agents in Python, PyTorch, "
            "FastAPI, WebRTC, and streaming audio transformers."
        ),
        "shipped": "Reduced turn-taking latency by 35% on enterprise customer-support voice bots.",
        "interests": "Conversational voice AI and enterprise customer automation startups.",
    },
    {
        "cv_id": "blind_cv_06",
        "title": "API Regression Testing & Quality Engineering (Bengaluru)",
        "cv_text": (
            "Nidhi Verma\nBengaluru\nBackend & QA Automation Engineer\n"
            "Built eBPF network traffic capture replay, automated contract tests, Playwright cross-browser "
            "runners, Go, TypeScript, Playwright, Docker, CI/CD."
        ),
        "shipped": "Created deterministic API record-replay test runner integrated into GitHub Actions.",
        "interests": "Developer testing automation, browser QA, and API quality tooling.",
    },
]


def _blind_order_key(cv_id: str, startup_id: str) -> str:
    return hashlib.sha256(f"{cv_id}::{startup_id}".encode("utf-8")).hexdigest()


def generate_blind_packet(
    packet_md_path: Path = DEFAULT_PACKET_MD,
    template_json_path: Path = DEFAULT_TEMPLATE_JSON,
) -> dict:
    hybrid = HybridStartupMatcher(auto_download_embeddings=False)
    tfidf = HybridStartupMatcher(auto_download_embeddings=False, embedding_mode="tfidf")

    md_lines = [
        "# ReachMap — Blind Held-Out Human Evaluation Packet",
        "",
        "> **Status:** `awaiting_independent_human_raters` (`human_rated_count = 0`).",
        "> **Purpose:** Obtain unbiased, blind relevance ratings (`0`, `1`, `2`) from two independent reviewers on 6 held-out candidate CVs (disjoint from internal diagnostic fixtures).",
        "> **Blinding protocol:** Candidates per CV merge Top-5 outputs from Hybrid (`all-MiniLM-L6-v2` + BM25 + affinity) and TF-IDF fallback, then appear in deterministic hash-shuffled order with ranker identities and internal scores hidden.",
        "",
        "## Scoring Rubric",
        "- **`0` — Not relevant:** Role focus, tech stack, or domain mismatches the candidate CV.",
        "- **`1` — Plausible outreach:** Reasonable secondary or adjacent engineering fit worth considering.",
        "- **`2` — Strong founder target:** Direct product, technical stack, and geography/track match.",
        "",
        "## How to Complete & Score",
        "1. Two reviewers independently fill `" + str(template_json_path.name) + "` (`rater_a` and `rater_b` integers `0 | 1 | 2`).",
        "2. Run: `python backend/scripts/score_blind_eval.py data/blind_eval_template.json`",
        "",
    ]

    rating_rows: list[dict] = []

    for cv in HELD_OUT_CVS:
        facts = parse_profile_facts(cv["cv_text"], cv["shipped"], cv["interests"])
        prof = UserProfile(
            id=cv["cv_id"],
            cv_text=cv["cv_text"],
            shipped_answer=cv["shipped"],
            interests_answer=cv["interests"],
            extracted=facts,
            created_at="2026-12-07T00:00:00Z",
        )
        h_top5 = hybrid.rank(prof)[:5]
        t_top5 = tfidf.rank(prof)[:5]

        pooled: dict[str, dict] = {}
        for m in h_top5:
            pooled[m.startup.id] = {
                "startup": m.startup,
                "hybrid_rank": m.rank,
                "tfidf_rank": None,
            }
        for m in t_top5:
            entry = pooled.setdefault(
                m.startup.id,
                {"startup": m.startup, "hybrid_rank": None, "tfidf_rank": None},
            )
            entry["tfidf_rank"] = m.rank

        shuffled = sorted(
            pooled.items(),
            key=lambda kv: _blind_order_key(cv["cv_id"], kv[0]),
        )

        md_lines.extend([
            f"## {cv['cv_id']}: {cv['title']}",
            f"- **CV Summary:** {cv['cv_text'].replace(chr(10), ' · ')}",
            f"- **Shipped:** {cv['shipped']}",
            f"- **Interests:** {cv['interests']}",
            "",
            "| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |",
            "|---|---|---|---|---|---|---|",
        ])

        for item_idx, (sid, info) in enumerate(shuffled, start=1):
            s = info["startup"]
            blind_id = f"{cv['cv_id']}_item_{item_idx:02d}"
            stack = ", ".join(s.tech_stack[:6])
            summary = f"{s.one_liner} (`{stack}`)"
            md_lines.append(
                f"| `{blind_id}` | **{s.company}** (`{s.domain}` · {s.sector}) | {s.hq_city} | {s.founder.name} ({s.founder.role}) | {summary} | ___ | ___ |"
            )
            rating_rows.append({
                "blind_item_id": blind_id,
                "cv_id": cv["cv_id"],
                "startup_id": sid,
                "company": s.company,
                "model_rank": info["hybrid_rank"] if info["hybrid_rank"] is not None else 99,
                "hybrid_rank": info["hybrid_rank"],
                "tfidf_rank": info["tfidf_rank"],
                "rater_a": None,
                "rater_b": None,
            })

        md_lines.append("")

    payload = {
        "schema_version": "1.0",
        "status": "awaiting_independent_human_raters",
        "human_rated_count": 0,
        "dataset_startup_count": len(hybrid.startups),
        "cv_count": len(HELD_OUT_CVS),
        "rubric": {
            "0": "Not relevant",
            "1": "Plausible outreach",
            "2": "Strong founder target",
        },
        "ratings": rating_rows,
    }

    packet_md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    template_json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Export held-out blind human evaluation packet")
    parser.add_argument("--markdown", type=Path, default=DEFAULT_PACKET_MD)
    parser.add_argument("--json", type=Path, default=DEFAULT_TEMPLATE_JSON)
    args = parser.parse_args()
    payload = generate_blind_packet(args.markdown, args.json)
    print(
        f"Exported blind evaluation packet: {payload['cv_count']} held-out CVs, "
        f"{len(payload['ratings'])} pooled startup pairs -> {args.markdown.name} + {args.json.name} "
        f"(human_rated_count={payload['human_rated_count']})"
    )


if __name__ == "__main__":
    main()
