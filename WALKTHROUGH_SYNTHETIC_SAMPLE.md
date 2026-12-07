# ReachMap — Reproducible End-to-End Synthetic Sample Walkthrough

> Generated automatically by [`backend/scripts/run_sample_walkthrough.py`](backend/scripts/run_sample_walkthrough.py) against an isolated temporary SQLite DB (`create_app` imported from `app.factory` using threadless `httpx.ASGITransport`).
> Scope Note: Single-fixture demonstration on `sample_profiles[0]`, not a cross-CV ranking benchmark. In this verified run, ranking uses local semantic embeddings (`all-MiniLM-L6-v2`) + `BM25` (RRF $k=60$), while email drafting uses deterministic rule-based synthesis (`grounded-nlg`) rather than a live LLM call.
> Startup count: **50** curated Indian startups.

---

## 1. Candidate Input & Extracted Facts ("What ReachMap Read")

- **Sample Profile:** Full-Stack & AI Systems Grad (Bengaluru)
- **Parsed Name & Location:** Aarav Mehta (Bengaluru)
- **Education:** Sample Institute of Technology — B.E. Computer Science and Engineering (2022–2026)
- **Companies / Experience:** Software Engineering Intern, Acme Cloud Systems, Python Developer Intern, FinScale Labs (Bengaluru), Android Developer Intern, CareBridge Health (Remote)
- **Projects:** PromptGate, TaskMesh, ReviewPulse
- **Skills Extracted (32):** Python, TypeScript, JavaScript, Rust, C++, Java, Kotlin, SQL, React.js, FastAPI, Django, Flask, REST APIs, PostgreSQL, SQLite, ChromaDB
- **Detected Answer Highlights:** ChromaDB, RAG, BM25, LLM-as-judge, AI agents, Playwright, Bengaluru, remote, PromptGate, TaskMesh

---

## 2. Top 5 Ranked Indian Startup Founders (Pool-Relative Prototype Index 56–97)

| Rank | Pool Index | Founder | Startup | Connection Pills | Concrete Match Reason |
|---|---|---|---|---|---|
| #1 | 96 | Vaibhavi Gangwar (Co-Founder & CEO) | Maxim AI (`getmaxim.ai`) | Python, TypeScript, AI Evaluation, Bengaluru | CV/project stack: Python, TypeScript, React.js, LLM Evals · Interest/theme overlap: AI Evaluation, AI Agents · Based in Bengaluru |
| #2 | 93 | Abhishek Nayak (Co-Founder & CEO) | Appsmith (`appsmith.com`) | React.js, TypeScript, Open Source, Bengaluru | CV/project stack: React.js, TypeScript, Java, REST APIs · Interest/theme overlap: Open Source, Full-Stack · Based in Bengaluru |
| #3 | 92 | Nayrhit Bhattacharya (Co-Founder) | Gushwork (`gushwork.ai`) | Python, FastAPI, AI Agents, Bengaluru | CV/project stack: Python, FastAPI, React.js, Playwright · Interest/theme overlap: AI Agents, Early-Stage · Based in Bengaluru |
| #4 | 88 | Soham Ganatra (Co-Founder) | Composio (`composio.dev`) | Python, TypeScript, AI Agents, Bengaluru | CV/project stack: Python, TypeScript, AI Agents, LangChain · Interest/theme overlap: AI Agents, Open Source · Based in Bengaluru |
| #5 | 88 | Gaurav Agarwal (Founder & CEO) | RagaAI (`raga.ai`) | Python, PyTorch, Agent Reliability, Bengaluru | CV/project stack: Python, PyTorch, FastAPI, React.js · Interest/theme overlap: Agent Reliability, Evaluation · Based in Bengaluru |

*(Important: Pool Index values normalize across the current 50-company curated set and are not calibrated probabilities of hiring fit.)*

---

## 3. Selected #1 Startup & Per-Field Auditable Citations

- **Startup:** Maxim AI (Seed, Bengaluru)
- **Founder:** Vaibhavi Gangwar — Co-Founder & CEO (B.Tech, IIT Delhi; MBA, Wharton School)
- **Why Relevant:** CV/project stack: Python, TypeScript, React.js, LLM Evals · Interest/theme overlap: AI Evaluation, AI Agents · Based in Bengaluru
- **RRF Breakdown:** Semantic `0.503` · BM25 `1.0` · Affinity `1.0`
- **Audited Public Sources (Automated HTML screening: 4/4 fields (founder+role co-located; 2026-12-07)):** [https://www.getmaxim.ai](https://www.getmaxim.ai), [https://www.elevationcapital.com/portfolio/maxim](https://www.elevationcapital.com/portfolio/maxim), [https://github.com/maximhq/bifrost](https://github.com/maximhq/bifrost), [https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/](https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/), [https://www.getmaxim.ai/blog](https://www.getmaxim.ai/blog), [https://startupmap.in/startups/maxim-ai](https://startupmap.in/startups/maxim-ai)
- **Per-Field Evidence Mapping:**
  - `founder`: [https://www.elevationcapital.com/portfolio/maxim](https://www.elevationcapital.com/portfolio/maxim), [https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/](https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/)
  - `stage_and_location`: [https://www.elevationcapital.com/portfolio/maxim](https://www.elevationcapital.com/portfolio/maxim), [https://startupmap.in/startups/maxim-ai](https://startupmap.in/startups/maxim-ai)
  - `product_and_stack`: [https://www.getmaxim.ai](https://www.getmaxim.ai), [https://github.com/maximhq/bifrost](https://github.com/maximhq/bifrost), [https://www.getmaxim.ai/blog](https://www.getmaxim.ai/blog)
  - `recent_hook`: [https://www.getmaxim.ai](https://www.getmaxim.ai), [https://github.com/maximhq/bifrost](https://github.com/maximhq/bifrost), [https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/](https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/)

---

## 4. Email Pattern Heuristics & What Live DNS Can vs. Cannot Confirm

- **Candidate Patterns:** `v***@getmaxim.ai` (`{first}@{domain}`), `v***.g***@getmaxim.ai` (`{first}.{last}@{domain}`), `v***g***@getmaxim.ai` (`{first}{last}@{domain}`)
- **Live DNS Check (`getmaxim.ai`):**
  - `mx_valid`: `True` (`aspmx.l.google.com, alt1.aspmx.l.google.com`)
  - `inferred_provider`: `Google Workspace`
  - `has_spf`: `True` · `has_dmarc`: `True`
  - `recipient_accepted`: **`False`**
- **Verification Boundary:** Live checks ran DNS MX/SPF/DMARC, homepage/.well-known/security.txt, and real-time HTTPS PyPI/npm/GitHub lookups (for curated OSS startups); SMTP probe disabled.
- **Catch-all Note:** High (Google Workspace / M365 frequently accept-all or tarpit unauthenticated SMTP probes)

---

## 5. Generated Cold Email Draft & Skill/Number Checks

- **Generator Mode:** `grounded-nlg`
- **Subject:** `Quick note from a Bengaluru builder · Python`
- **Check Status:** `checks_passed` (Recognized skill tokens, unit-bound numeric claims, and name/startup mentions matched parsed input.)
- **Scope Note:** Checks skill tokens, normalized number+unit claims, and name/startup mentions against parsed CV; does not verify narrative nuance, experience level, or qualitative founder/company claims.
- **Matched Tokens Checked:** Python, ChromaDB, BM25, Guardrails, TypeScript, Name: Aarav Mehta, Startup: Maxim AI

```text
Hi Vaibhavi,

I'm Aarav Mehta, a Computer Science builder from Sample Institute of Technology — B.E. Computer Science and Engineering (2022–2026) in Bengaluru. Looking at Maxim AI's public work in AI evaluation & observability, I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation.

On my end, promptGate: Multi-agent system with intent routing, hybrid retrieval (ChromaDB + BM25 via Reciprocal Rank Fusion), PII guardrails, sliding-window rate.

Would you be open to a quick 15-minute chat to learn more about what you're building at Maxim AI? Happy to share my resume or code links if helpful.

Best,
Aarav Mehta
```

---

## 6. Safe Test Send & Outreach Tracker Result

- **Channel:** `Simulated Outbox` (`demo.preview@example.invalid`)
- **Tracker Status:** `test_sent` (`days_since_sent = 0`)
- **Real founder email sent?** **No** (startup domains and subdomains are hard-blocked by `validate_safe_test_recipient`, and no resume attachment is claimed or sent).
