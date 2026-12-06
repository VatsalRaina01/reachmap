"""Reproducible 6-profile ranking diagnostic comparing Hybrid MiniLM, TF-IDF fallback, and BM25-only.

Measures domain/stack/city alignment against author-curated expected domain sets across 6 diverse
candidate profiles (NOT a blind human-labeled benchmark; explicitly labeled as diagnostic sanity check).
Writes measured output to RANKING_EVAL_REPORT.md.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import SAMPLE_PROFILES_PATH  # noqa: E402
from app.cv_parser import parse_profile_facts  # noqa: E402
from app.matcher import HybridStartupMatcher  # noqa: E402
from app.schemas import UserProfile  # noqa: E402

REPORT_PATH = ROOT_DIR / "RANKING_EVAL_REPORT.md"


def _build_eval_cases() -> list[dict]:
    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    return [
        {
            "label": "1. AI Evals & Agent Systems Grad (Bengaluru)",
            "cv_text": samples[0]["cv_text"],
            "shipped": samples[0]["shipped_answer"],
            "interests": samples[0]["interests_answer"],
            "expected_relevant": {"maxim-ai", "raga-ai", "portkey", "composio", "sarvam-ai", "gushwork", "truefoundry", "appsmith", "postman"},
        },
        {
            "label": "2. Distributed Systems & FinTech Backend (Mumbai)",
            "cv_text": samples[1]["cv_text"],
            "shipped": samples[1]["shipped_answer"],
            "interests": samples[1]["interests_answer"],
            "expected_relevant": {"setu", "razorpay", "jar", "plum", "scapia", "signoz", "last9", "hasura"},
        },
        {
            "label": "3. Conversational Voice AI & Audio ML Engineer (Pune)",
            "cv_text": (
                "Siddharth Kulkarni\nPune\nB.Tech ECE, COEP Pune\n"
                "Projects\n- Built low-latency Hindi-English voice streaming ASR + TTS assistant in Python, PyTorch, WebRTC, and FastAPI."
            ),
            "shipped": "Shipped real-time Hindi voice agent with WebRTC and PyTorch speech synthesis.",
            "interests": "Voice AI, Indic LLMs, and real-time audio startups in Pune or Bengaluru.",
            "expected_relevant": {"smallest-ai", "sarvam-ai", "murf-ai", "100ms", "convin", "nurix-ai", "limechat"},
        },
        {
            "label": "4. Cloud Security, Compliance & SRE Tooling (Bengaluru)",
            "cv_text": (
                "Meera Nair\nBengaluru\nExperience\nSecurity & DevOps Engineer\n"
                "Projects\n- Automated Kubernetes SOC2 security auditing, OpenTelemetry collector pipelines, Go, Docker, PostgreSQL."
            ),
            "shipped": "Built automated cloud compliance and OpenTelemetry observability pipelines.",
            "interests": "Cybersecurity compliance, observability, or DevOps infrastructure in Bengaluru.",
            "expected_relevant": {"sprinto", "signoz", "last9", "truefoundry", "browserstack"},
        },
        {
            "label": "5. Open-Source React & API Developer Tools (Remote)",
            "cv_text": (
                "Rohan Sharma\nProjects\n"
                "- Open-source API client and REST/GraphQL workbench built in TypeScript, React.js, Node.js, Tailwind CSS, GraphQL."
            ),
            "shipped": "Maintained open-source GraphQL & REST API client in React and TypeScript.",
            "interests": "Open-source developer tools, APIs, remote engineering teams.",
            "expected_relevant": {"hoppscotch", "appsmith", "postman", "hasura", "browserstack", "composio"},
        },
        {
            "label": "6. Sparse / Minimal Fresher CV (No City Given, Python & SQL)",
            "cv_text": "Karan Mehta\nB.Tech fresher. Built college database dashboard in Python and PostgreSQL.",
            "shipped": "",
            "interests": "",
            "expected_relevant": set(),
        },
    ]


def main() -> None:
    hybrid_minilm = HybridStartupMatcher(auto_download_embeddings=False)
    hybrid_tfidf = HybridStartupMatcher(auto_download_embeddings=False, embedding_mode="tfidf")
    cases = _build_eval_cases()

    lines = [
        "# ReachMap — Multi-CV Ranking Diagnostic Report",
        "",
        f"> Generated automatically by `backend/scripts/evaluate_ranking_profiles.py` across **{len(cases)} diverse candidate fixtures** and **{len(hybrid_minilm.startups)} curated startups**.",
        f"> Semantic encoder active in this run: **`{'all-MiniLM-L6-v2' if hybrid_minilm._embed_model is not None else 'tfidf-cosine fallback'}`**.",
        "> **Scope & Honesty Note:** Expected domain sets per fixture are **small, self-authored diagnostic heuristics**, NOT blind human ground truth or statistically valid relevance proof. `Precision@5` / `NDCG@5` gaps on 5 targeted fixtures are too small/self-scored to substantiate real-world ranking superiority over TF-IDF without held-out human-labeled CVs.",
        "",
        "| Candidate Archetype | Precision@5 & NDCG@5 (Hybrid vs. TF-IDF vs. BM25-only) | Top 3 Ranked Founders (Hybrid) | City / Stack Signal |",
        "|---|---|---|---|",
    ]

    def _ndcg5(ids: list[str], rel_set: set[str]) -> float:
        if not rel_set:
            return 0.0
        dcg = sum((1.0 / math.log2(i + 2)) for i, sid in enumerate(ids[:5]) if sid in rel_set)
        ideal_k = min(5, len(rel_set))
        idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_k)) or 1.0
        return dcg / idcg

    for idx, case in enumerate(cases, start=1):
        facts = parse_profile_facts(case["cv_text"], case["shipped"], case["interests"])
        prof = UserProfile(
            id=f"eval_{idx}",
            cv_text=case["cv_text"],
            shipped_answer=case["shipped"],
            interests_answer=case["interests"],
            extracted=facts,
            created_at="2026-12-06T00:00:00Z",
        )

        t0 = time.perf_counter()
        ranked_h = hybrid_minilm.rank(prof)
        ms_h = (time.perf_counter() - t0) * 1000.0
        ranked_t = hybrid_tfidf.rank(prof)

        # Pure BM25 ordering (lexical only, no semantic or structured affinity)
        bm25_raw = hybrid_tfidf._bm25.get_scores(case["cv_text"].lower().split())
        bm25_order = [
            hybrid_tfidf.startups[i].id
            for i in sorted(range(len(hybrid_tfidf.startups)), key=lambda i: float(bm25_raw[i]), reverse=True)
        ]

        expected = case["expected_relevant"]
        if expected:
            h_ids = [m.startup.id for m in ranked_h[:5]]
            t_ids = [m.startup.id for m in ranked_t[:5]]
            h_hits = sum(1 for sid in h_ids if sid in expected)
            t_hits = sum(1 for sid in t_ids if sid in expected)
            b_hits = sum(1 for sid in bm25_order[:5] if sid in expected)
            h_ndcg = _ndcg5(h_ids, expected)
            t_ndcg = _ndcg5(t_ids, expected)
            b_ndcg = _ndcg5(bm25_order, expected)
            hits_col = (
                f"Hybrid **{h_hits}/5** (`NDCG {h_ndcg:.2f}`) · "
                f"TF-IDF {t_hits}/5 (`{t_ndcg:.2f}`) · "
                f"BM25 {b_hits}/5 (`{b_ndcg:.2f}`) · {ms_h:.1f}ms"
            )
        else:
            hits_col = f"No target constraints (sparse input; {ms_h:.1f}ms; parsed location=`{facts.location or 'none'}`)"

        top3 = ", ".join(f"#{m.rank} {m.startup.company} (`Pool {m.match_score}`)" for m in ranked_h[:3])
        sig_rate = sum(1 for m in ranked_h[:5] if (m.shared_skills or m.shared_themes))
        sig_col = f"{sig_rate}/5 with shared skill/theme overlap; city=`{facts.location or 'none'}`"
        lines.append(f"| {case['label']} | {hits_col} | {top3} | {sig_col} |")

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    print("\n".join(lines[6:]))


if __name__ == "__main__":
    main()
