# ReachMap — Multi-CV Ranking Diagnostic Report

> Generated automatically by `backend/scripts/evaluate_ranking_profiles.py` across **6 diverse candidate fixtures** and **50 curated startups**.
> Semantic encoder active in this run: **`all-MiniLM-L6-v2`**.
> **Scope & Honesty Note:** Expected domain sets per fixture are **small, self-authored internal diagnostic heuristics** (`5` targeted fixtures + `1` sparse control), **NOT** blind human ground truth or statistically significant relevance proof. `0` independent human ratings are currently collected (`human_rated_count = 0`); see `BLIND_EVAL_PACKET.md` + `backend/scripts/score_blind_eval.py` for independent rater scoring.

| Candidate Archetype | Precision@5 & NDCG@5 (Hybrid vs. TF-IDF vs. BM25-only) | Top 3 Ranked Founders (Hybrid) | City / Stack Signal |
|---|---|---|---|
| 1. AI Evals & Agent Systems Grad (Bengaluru) | Hybrid **5/5** (`NDCG 1.00`) · TF-IDF 4/5 (`0.87`) · BM25 1/5 (`0.21`) · 88.0ms | #1 Maxim AI (`Pool 96`), #2 Appsmith (`Pool 93`), #3 Gushwork (`Pool 92`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 2. Mixed Full-Stack, Infra & FinTech Backend (Mumbai) | Hybrid **1/5** (`NDCG 0.34`) · TF-IDF 2/5 (`0.55`) · BM25 3/5 (`0.72`) · 77.0ms | #1 SigNoz (`Pool 96`), #2 Appsmith (`Pool 94`), #3 ToolJet (`Pool 94`) | 5/5 with shared skill/theme overlap; city=`Mumbai` |
| 3. Conversational Voice AI & Audio ML Engineer (Pune) | Hybrid **5/5** (`NDCG 1.00`) · TF-IDF 5/5 (`1.00`) · BM25 3/5 (`0.64`) · 47.9ms | #1 Smallest.ai (`Pool 96`), #2 Observe.AI (`Pool 92`), #3 Sarvam AI (`Pool 91`) | 5/5 with shared skill/theme overlap; city=`Pune` |
| 4. Cloud Security, Compliance & SRE Tooling (Bengaluru) | Hybrid **4/5** (`NDCG 0.87`) · TF-IDF 4/5 (`0.87`) · BM25 3/5 (`0.72`) · 38.3ms | #1 Druva (`Pool 96`), #2 SigNoz (`Pool 95`), #3 Last9 (`Pool 94`) | 5/5 with shared skill/theme overlap; city=`Bengaluru` |
| 5. Open-Source React & API Developer Tools (Remote) | Hybrid **5/5** (`NDCG 1.00`) · TF-IDF 4/5 (`0.85`) · BM25 3/5 (`0.72`) · 38.4ms | #1 Hoppscotch (`Pool 96`), #2 ToolJet (`Pool 93`), #3 Appsmith (`Pool 91`) | 5/5 with shared skill/theme overlap; city=`Remote` |
| 6. Sparse / Minimal Fresher CV (No City Given, Python & SQL) | No target constraints (sparse input; 24.7ms; parsed location=`none`) | #1 Convin (`Pool 96`), #2 Frappe (`Pool 95`), #3 Setu (`Pool 94`) | 5/5 with shared skill/theme overlap; city=`none` |
| **Mean across 5 constrained fixtures** | **Hybrid `P@5 0.80` / `NDCG 0.84`** · TF-IDF `0.76` / `0.83` · BM25 `0.52` / `0.60` | Internal diagnostic only (`n=5` CVs) | Not statistically powered human validation |

## Paired Failure & Contrast Analysis (Observed Per-Fixture Behavior)

Each fixture below prints live measured ranker behavior on the 50-startup pool rather than tuning heuristics away from failure cases:

- **1. AI Evals & Agent Systems Grad (Bengaluru)** (`Hybrid NDCG 1.00` vs. `TF-IDF 0.87`)
  - Hybrid Top-5: `maxim-ai` (hit; sem=0.503, bm25=1.000, aff=1.00), `appsmith` (hit; sem=0.531, bm25=0.749, aff=1.00), `gushwork` (hit; sem=0.507, bm25=0.793, aff=1.00), `composio` (hit; sem=0.484, bm25=0.647, aff=1.00), `raga-ai` (hit; sem=0.394, bm25=0.788, aff=1.00)
  - TF-IDF Top-5: `maxim-ai` (hit), `gushwork` (hit), `appsmith` (hit), `raga-ai` (hit), `browserstack` (miss)
- **2. Mixed Full-Stack, Infra & FinTech Backend (Mumbai)** (`Hybrid NDCG 0.34` vs. `TF-IDF 0.55`)
  - Hybrid Top-5: `signoz` (hit; sem=0.599, bm25=1.000, aff=1.00), `appsmith` (miss; sem=0.645, bm25=0.730, aff=1.00), `tooljet` (miss; sem=0.685, bm25=0.730, aff=1.00), `frappe` (miss; sem=0.598, bm25=0.823, aff=1.00), `keploy` (miss; sem=0.552, bm25=0.794, aff=1.00)
  - TF-IDF Top-5: `signoz` (hit), `last9` (hit), `keploy` (miss), `appsmith` (miss), `frappe` (miss)
- **3. Conversational Voice AI & Audio ML Engineer (Pune)** (`Hybrid NDCG 1.00` vs. `TF-IDF 1.00`)
  - Hybrid Top-5: `smallest-ai` (hit; sem=0.769, bm25=1.000, aff=0.70), `observe-ai` (hit; sem=0.728, bm25=0.779, aff=0.63), `sarvam-ai` (hit; sem=0.667, bm25=0.656, aff=0.70), `murf-ai` (hit; sem=0.720, bm25=0.606, aff=0.54), `uniphore` (hit; sem=0.645, bm25=0.478, aff=0.59)
  - TF-IDF Top-5: `smallest-ai` (hit), `observe-ai` (hit), `sarvam-ai` (hit), `100ms` (hit), `murf-ai` (hit)
- **4. Cloud Security, Compliance & SRE Tooling (Bengaluru)** (`Hybrid NDCG 0.87` vs. `TF-IDF 0.87`)
  - Hybrid Top-5: `druva` (hit; sem=0.616, bm25=0.760, aff=0.81), `signoz` (hit; sem=0.625, bm25=0.927, aff=0.65), `last9` (hit; sem=0.536, bm25=1.000, aff=0.74), `sprinto` (hit; sem=0.610, bm25=0.851, aff=0.43), `setu` (miss; sem=0.588, bm25=0.546, aff=0.56)
  - TF-IDF Top-5: `last9` (hit), `signoz` (hit), `druva` (hit), `sprinto` (hit), `setu` (miss)
- **5. Open-Source React & API Developer Tools (Remote)** (`Hybrid NDCG 1.00` vs. `TF-IDF 0.85`)
  - Hybrid Top-5: `hoppscotch` (hit; sem=0.659, bm25=1.000, aff=0.77), `tooljet` (hit; sem=0.656, bm25=0.868, aff=0.66), `appsmith` (hit; sem=0.596, bm25=0.969, aff=0.55), `hasura` (hit; sem=0.577, bm25=0.806, aff=0.48), `plane` (hit; sem=0.517, bm25=0.684, aff=0.55)
  - TF-IDF Top-5: `hoppscotch` (hit), `appsmith` (hit), `tooljet` (hit), `signoz` (miss), `hasura` (hit)

### Root Causes Observed in Multi-Variant Contrasts
1. **Generic Full-Stack Stack Density Dilutes FinTech Intent (`Profile #2`, Mixed Full-Stack + FinTech):** When a candidate combines high-frequency general stack tokens (`Python`, `TypeScript`, `React.js`, `PostgreSQL`, `Docker`, `REST APIs`, `Open Source`) with one FinTech keyword, dense MiniLM embeddings and BM25/TF-IDF both elevate open-source developer tools (`Appsmith`, `ToolJet`, `Frappe`, `Keploy`) above dedicated FinTech companies (`Setu`, `Razorpay`, `Zerodha`, `Cashfree`). TF-IDF still surfaces `Last9` alongside `SigNoz` when exact telemetry tokens (`OpenTelemetry`, `ClickHouse`, `Go`) match cleanly.
2. **Dense Concept Matching Helps Paraphrased Cybersecurity & Conversational Voice Fit (`Profiles #3 & #4`):** `all-MiniLM-L6-v2` elevates `Druva` (`semantic=0.616`) to `#1` for Cloud Security/Compliance (`Profile #4`) over pure token matching, and places voice-synthesis/conversational specialists (`Murf AI`, `Uniphore`) inside Top-5 ahead of general WebRTC SDKs (`100ms`, where TF-IDF token frequency alone lifts `100ms`).
3. **BM25-Only Underperforms Both Hybrid Variants:** Dropping semantic similarity and structured location/role affinity causes pure lexical BM25 to drop sharply whenever phrasing varies (`P@5` drops most visibly on semantic AI evaluation and OSS builder terminology).
