# ReachMap — Multi-CV Ranking Diagnostic Report

> Generated automatically by `backend/scripts/evaluate_ranking_profiles.py` across **6 diverse candidate fixtures** and **35 curated startups**.
> Semantic encoder active in this run: **`all-MiniLM-L6-v2`**.
> **Scope & Honesty Note:** Expected domain sets per fixture are **small, self-authored diagnostic heuristics**, NOT blind human ground truth or statistically valid relevance proof. `Precision@5` / `NDCG@5` gaps on 5 targeted fixtures are too small/self-scored to substantiate real-world ranking superiority over TF-IDF without held-out human-labeled CVs (`backend/scripts/score_blind_eval.py` provides the ready-to-run dual-rater Cohen's kappa scorer; zero independent human ratings have been collected yet).

| Candidate Archetype | Precision@5 & NDCG@5 (Hybrid vs. TF-IDF vs. BM25-only) | Top 3 Ranked Founders (Hybrid) | City / Stack Signal |
|---|---|---|---|
| 1. AI Evals & Agent Systems Grad (Bengaluru) | Hybrid **5/5** (`NDCG 1.00`) · TF-IDF 4/5 (`0.85`) · BM25 0/5 (`0.00`) · 153.2ms | #1 Maxim AI (`Pool 96`), #2 Appsmith (`Pool 94`), #3 Gushwork (`Pool 91`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 2. Distributed Systems & FinTech Backend (Mumbai) | Hybrid **3/5** (`NDCG 0.62`) · TF-IDF 3/5 (`0.70`) · BM25 3/5 (`0.68`) · 148.3ms | #1 SigNoz (`Pool 96`), #2 Appsmith (`Pool 93`), #3 Hoppscotch (`Pool 90`) | 5/5 with shared skill/theme overlap; city=`Mumbai` |
| 3. Conversational Voice AI & Audio ML Engineer (Pune) | Hybrid **4/5** (`NDCG 0.79`) · TF-IDF 4/5 (`0.83`) · BM25 2/5 (`0.49`) · 94.5ms | #1 Smallest.ai (`Pool 96`), #2 Observe.AI (`Pool 91`), #3 Sarvam AI (`Pool 90`) | 5/5 with shared skill/theme overlap; city=`Pune` |
| 4. Cloud Security, Compliance & SRE Tooling (Bengaluru) | Hybrid **4/5** (`NDCG 0.85`) · TF-IDF 3/5 (`0.72`) · BM25 3/5 (`0.68`) · 68.6ms | #1 SigNoz (`Pool 96`), #2 Last9 (`Pool 95`), #3 Sprinto (`Pool 89`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 5. Open-Source React & API Developer Tools (Remote) | Hybrid **4/5** (`NDCG 0.83`) · TF-IDF 3/5 (`0.68`) · BM25 2/5 (`0.55`) · 76.8ms | #1 Hoppscotch (`Pool 96`), #2 Appsmith (`Pool 91`), #3 SigNoz (`Pool 86`) | 5/5 with shared skill/theme overlap; city=`Remote` |
| 6. Sparse / Minimal Fresher CV (No City Given, Python & SQL) | No target constraints (sparse input; 50.2ms; parsed location=`none`) | #1 Convin (`Pool 96`), #2 Setu (`Pool 93`), #3 Last9 (`Pool 92`) | 5/5 with shared skill/theme overlap; city=`none` |
