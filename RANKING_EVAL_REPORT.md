# ReachMap — Multi-CV Ranking Diagnostic Report

> Generated automatically by `backend/scripts/evaluate_ranking_profiles.py` across **6 diverse candidate fixtures** and **70 curated startups**.
> Semantic encoder active in this run: **`all-MiniLM-L6-v2`**.
> **Scope & Honesty Note:** Expected domain sets per fixture are **small, self-authored internal diagnostic heuristics** (`5` targeted fixtures + `1` sparse control), **NOT** blind human ground truth or statistically significant relevance proof. `0` independent human ratings are currently collected (`human_rated_count = 0`); see `BLIND_EVAL_PACKET.md` + `backend/scripts/score_blind_eval.py` for independent rater scoring.

| Candidate Archetype | Precision@5 & NDCG@5 (Hybrid vs. TF-IDF vs. BM25-only) | Top 3 Ranked Founders (Hybrid) | City / Stack Signal |
|---|---|---|---|
| 1. AI Evals & Agent Systems Grad (Bengaluru) | Hybrid **4/5** (`NDCG 0.85`) · TF-IDF 5/5 (`1.00`) · BM25 2/5 (`0.35`) · 420.6ms | #1 Portkey (`Pool 96`), #2 Maxim AI (`Pool 96`), #3 Composio (`Pool 92`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 2. Mixed Full-Stack, Infra & FinTech Backend (Mumbai) | Hybrid **3/5** (`NDCG 0.65`) · TF-IDF 2/5 (`0.55`) · BM25 3/5 (`0.49`) · 289.8ms | #1 SigNoz (`Pool 96`), #2 Portkey (`Pool 90`), #3 Setu (`Pool 90`) | 5/5 with shared skill/theme overlap; city=`Mumbai` |
| 3. Conversational Voice AI & Audio ML Engineer (Pune) | Hybrid **5/5** (`NDCG 1.00`) · TF-IDF 5/5 (`1.00`) · BM25 2/5 (`0.51`) · 182.1ms | #1 Smallest.ai (`Pool 96`), #2 Sarvam AI (`Pool 94`), #3 Observe.AI (`Pool 93`) | 5/5 with shared skill/theme overlap; city=`Pune` |
| 4. Cloud Security, Compliance & SRE Tooling (Bengaluru) | Hybrid **4/5** (`NDCG 0.87`) · TF-IDF 4/5 (`0.87`) · BM25 3/5 (`0.68`) · 139.7ms | #1 SigNoz (`Pool 96`), #2 Druva (`Pool 96`), #3 Last9 (`Pool 94`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 5. Open-Source React & API Developer Tools (Remote) | Hybrid **4/5** (`NDCG 0.87`) · TF-IDF 4/5 (`0.85`) · BM25 3/5 (`0.53`) · 128.7ms | #1 Hoppscotch (`Pool 96`), #2 Appsmith (`Pool 93`), #3 ToolJet (`Pool 93`) | 5/5 with shared skill/theme overlap; city=`Remote` |
| 6. Sparse / Minimal Fresher CV (No City Given, Python & SQL) | No target constraints (sparse input; 83.0ms; parsed location=`none`) | #1 Setu (`Pool 96`), #2 Convin (`Pool 94`), #3 Razorpay (`Pool 94`) | 5/5 with shared skill/theme overlap; city=`none` |
| **Mean across 5 constrained fixtures** | **Hybrid `P@5 0.80` / `NDCG 0.85`** · TF-IDF `0.80` / `0.86` · BM25 `0.52` / `0.51` | Internal diagnostic only (`n=5` CVs) | Not statistically powered human validation |

## Paired Failure & Contrast Analysis (Observed Per-Fixture Behavior)

Each fixture below prints live measured ranker behavior on the 70-startup pool rather than tuning heuristics away from failure cases:

- **1. AI Evals & Agent Systems Grad (Bengaluru)** (`Hybrid NDCG 0.85` vs. `TF-IDF 1.00`)
  - Hybrid Top-5: `portkey` (hit; sem=0.727, bm25=0.761, aff=1.00), `maxim-ai` (hit; sem=0.638, bm25=1.000, aff=1.00), `composio` (hit; sem=0.684, bm25=0.619, aff=1.00), `plane` (miss; sem=0.675, bm25=0.650, aff=1.00), `raga-ai` (hit; sem=0.507, bm25=0.807, aff=1.00)
  - TF-IDF Top-5: `maxim-ai` (hit), `portkey` (hit), `raga-ai` (hit), `gushwork` (hit), `composio` (hit)
- **2. Mixed Full-Stack, Infra & FinTech Backend (Mumbai)** (`Hybrid NDCG 0.65` vs. `TF-IDF 0.55`)
  - Hybrid Top-5: `signoz` (hit; sem=0.588, bm25=1.000, aff=1.00), `portkey` (miss; sem=0.570, bm25=0.626, aff=1.00), `setu` (hit; sem=0.656, bm25=0.642, aff=0.85), `cashfree` (hit; sem=0.639, bm25=0.545, aff=0.90), `appsmith` (miss; sem=0.592, bm25=0.781, aff=0.81)
  - TF-IDF Top-5: `signoz` (hit), `last9` (hit), `keploy` (miss), `portkey` (miss), `appsmith` (miss)
- **3. Conversational Voice AI & Audio ML Engineer (Pune)** (`Hybrid NDCG 1.00` vs. `TF-IDF 1.00`)
  - Hybrid Top-5: `smallest-ai` (hit; sem=0.775, bm25=1.000, aff=0.94), `sarvam-ai` (hit; sem=0.724, bm25=0.850, aff=0.94), `observe-ai` (hit; sem=0.769, bm25=0.824, aff=0.88), `100ms` (hit; sem=0.646, bm25=0.886, aff=0.72), `murf-ai` (hit; sem=0.712, bm25=0.709, aff=0.69)
  - TF-IDF Top-5: `smallest-ai` (hit), `sarvam-ai` (hit), `observe-ai` (hit), `100ms` (hit), `murf-ai` (hit)
- **4. Cloud Security, Compliance & SRE Tooling (Bengaluru)** (`Hybrid NDCG 0.87` vs. `TF-IDF 0.87`)
  - Hybrid Top-5: `signoz` (hit; sem=0.649, bm25=0.974, aff=0.78), `druva` (hit; sem=0.629, bm25=0.835, aff=0.88), `last9` (hit; sem=0.548, bm25=1.000, aff=0.84), `sprinto` (hit; sem=0.643, bm25=0.841, aff=0.67), `setu` (miss; sem=0.627, bm25=0.615, aff=0.77)
  - TF-IDF Top-5: `last9` (hit), `signoz` (hit), `druva` (hit), `sprinto` (hit), `quick-heal` (miss)
- **5. Open-Source React & API Developer Tools (Remote)** (`Hybrid NDCG 0.87` vs. `TF-IDF 0.85`)
  - Hybrid Top-5: `hoppscotch` (hit; sem=0.754, bm25=0.895, aff=0.70), `appsmith` (hit; sem=0.724, bm25=1.000, aff=0.49), `tooljet` (hit; sem=0.725, bm25=0.836, aff=0.54), `hasura` (hit; sem=0.644, bm25=0.774, aff=0.48), `signoz` (miss; sem=0.619, bm25=0.810, aff=0.43)
  - TF-IDF Top-5: `hoppscotch` (hit), `appsmith` (hit), `tooljet` (hit), `signoz` (miss), `keploy` (hit)

### Engineering Takeaways & Remaining Boundaries
1. **IDF Skill Weighting + Domain-Intent Clusters Mitigated FinTech Dilution (`Profile #2`):** Weighting rare vertical signals (`FinTech`, `UPI`, `Payments`, `OpenTelemetry`, `ClickHouse`) above ubiquitous full-stack tools (`React.js`, `PostgreSQL`, `Docker`) moved FinTech API/payment teams (`Setu`, `Cashfree Payments`, `Razorpay`) up beside observability (`SigNoz`, `Last9`), though mixed-interest CVs still occasionally surface strong OSS/SaaS overlap in slots #4–#5.
2. **Hybrid MiniLM vs. TF-IDF Remains Close on Small Targeted Fixtures (`n=5`):** On clean lexical profiles (`Profile #2` telemetry/payments or `Profile #4` Go/OpenTelemetry), TF-IDF matches or tracks dense MiniLM closely; MiniLM adds edge on paraphrased/concept queries (`Profile #5` React/GraphQL/API tools and `Druva` cloud security). Neither constitutes blind human proof without independent ratings (`BLIND_EVAL_PACKET.md`).
3. **BM25-Only Underperforms Both Hybrid Variants:** Dropping semantic similarity and structured location/sector affinity consistently hurts lexical-only `BM25` whenever candidate phrasing differs from catalog wording.
