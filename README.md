# ReachMap — Curated Founder Outreach Studio for Indian Startups

**Start Here — Deliverables & Links:**
- **Public GitHub Repo:** https://github.com/VatsalRaina01/reachmap
- **Methodology Google Doc:** https://docs.google.com/document/d/16CQyPbWs2XP8qSUDf-9r2GiBOMNxKmQT0omsM9LgpRU/edit *(all 9 required headings formatted; link sharing enabled by owner)*
- **Live Hosted Demo URL:** https://vatsal-reachmap.13-205-173-135.sslip.io *(AWS EC2 `ap-south-1` Elastic IP Docker + Caddy Let's Encrypt HTTPS; verified via `/api/health` including `deployed_commit`, `public_demo_mode: true`, `smtp_self_enabled: false`, `embedding_mode: "all-MiniLM-L6-v2"`, `startups_count: 50`)*
- **Fastest 60-second Local Walkthrough:** Run `uvicorn backend.app.main:app --port 7860` inside `reachmap/`, open `http://localhost:7860`, upload a PDF or click **Quick try** on Sample 1 (`Aarav Mehta` synthetic profile — `Full-Stack & AI Systems Grad`), inspect **People -> Dossier / Drawer -> Citations** (`Unverified bio note · omitted from ranking & drafts` pills on Experience/Education and explicit `Curated 50-startup dataset` + `Automated HTML screening` notices), visit **`Email Lab`** to review the **4-bucket Discovery & Verification Coverage**, **Direct Summary: Cost per 1,000 Founders**, live DNS + **real-time HTTPS PyPI/npm/GitHub OSS discovery** across **18 curated OSS domains** (alongside the **10-startup non-sending RCPT canary benchmark**), generate deterministic template outreach via **`Start Template Drafts`** / **`Messages`** (`Template mode · grounded-nlg`, `ollama_reachable: false` on hosted demo), log a **`Simulated Outbox`** send in **`Tracker`**, and test **`Delete My Data`**.

ReachMap is an open-source, zero-API-key cold-emailing and founder-matching prototype inspired by [mpped.com](https://mpped.com) and Proofr's UI craft for candidates reaching out to a **curated dataset of 50 Indian startups**.

- **Zero API keys required:** Built on open-source local tooling (`pdfplumber`, `all-MiniLM-L6-v2` with true IDF-weighted TF-IDF cosine fallback, `rank-bm25`, `dnspython`, deterministic `grounded-nlg` template synthesis, optional local `Ollama`, and narrow skill + unit-bound numeric grounding checks).
- **Hardened demo security & session boundaries (no login required):**
  - Unique per-browser `X-ReachMap-Session` token (`localStorage` -> `sessionStorage` -> unique per-tab memory fallback, never a shared fallback ID). **Session tokens isolate visitor browser workspaces and are NOT user authentication.**
  - Lightweight in-memory per-IP + per-session rate limiting (`429`) ignoring untrusted `X-Forwarded-For` unless `TRUST_PROXY_HEADERS=1`, plus peer-IP TOCTOU socket verification and strict curated-domain restriction (`SSRF` protection) for live DNS/HTTP checks.
  - Indexed SQLite `profiles(created_at, session_id)` enforcing continuous `24h` TTL expiry on reads/writes + explicit session-wide `DELETE /api/session` (alongside `DELETE /api/profile/{id}`), pre-multipart `Content-Length` + streaming 64 KB `413` PDF limits, and server SMTP locked behind both `REACHMAP_PUBLIC_DEMO_MODE=0` and opt-in `ALLOW_LOCAL_SMTP_SELF=1` + `TEST_RECIPIENT_ALLOWLIST` + domain/subdomain blocks.
- **Explicit honesty boundaries:**
  - Heuristic CV parser (`"Suggested Facts (Confirm or Edit)"`) never assumes a default city when omitted and separates demonstrated CV/project skills (`cv_text + shipped_answer`) from stated future interests (`interests_answer`); unverified founder `education`, `past_companies`, `bio`, and `interests` are omitted from both draft prose and matcher ranking vectors until source-audited.
  - Pool-relative prototype rank index (`56–97`) is not calibrated hiring probability; default drafts use **deterministic templates (`grounded-nlg`)**, not a live LLM call; pattern orderings omit unsupported probabilities; follow-ups on Simulated Outbox entries generate `[Simulated Follow-Up Template]` previews rather than claiming real delivery; and `human_reviewed_count = 0` is surfaced explicitly alongside automated HTML co-occurrence counts.

---

## Direct Summary: Cost per 1,000 Founders

- **What runs free in this prototype today (`$0` API fee):** Curated **18 OSS-indexed domains** (live HTTPS PyPI/npm/GitHub commit-author lookup) + `dnspython` MX/SPF/DMARC resolution + local non-sending port-25 `RCPT TO` canary checks where port 25 is open (~`1.8s/domain`). **Does NOT scale free to 1,000 arbitrary startups**, because closed-source SaaS companies lack OSS packages, ~half of tested startups use catch-all MX, and hosted cloud VMs (like EC2) block outbound port `25`.
- **Infrastructure cost:** Hosted on AWS EC2 `ap-south-1` `t3.micro` + EBS + attached Elastic IP (`~$7–$9/month` On-Demand outside Free Tier/credits).
- **Unautomated human research labor:** Cross-checking founder identity manually against packages/commits took **`~3.5 minutes/founder`** across our 10-startup study (**~58 human-hours per 1,000 closed-source/non-indexed leads** unless automated).
- **Proposed paid scaling path (`1` pattern checked per founder; `k` patterns scales `k×`; vendor pricing verified HTTP 200 on `2026-12-06`, not executed live):**
  - **Hybrid Waterfall (Reoon PAYG):** Prune invalid-MX and non-catch-all domains free via DNS/canary, then verify an illustrative `35%` catch-all slice (`$11.90`/10k non-expiring credits) ≈ **`~$0.42/1k` marginal** (`$11.90` upfront pack).
  - **Full Bulk Verification:** **MillionVerifier** `$3.90/1k` (`$39`/10k upfront) or **NeverBounce** `$5.00/1k` (`$50`/10k upfront, `12-mo` expiry); **Hunter.io Starter** `$49/mo` (`2,000` credits = `$24.50/1k` searches).

---

## Reproducible Evidence & Scripts

- **Live 18-Domain OSS Endpoint Discovery, 4-Bucket Coverage UI & 10-Startup Canary Benchmark (`backend/app/email_finder.py` & `data/founder_email_research.json`):** For **18 curated OSS Indian startup domains** (`truefoundry.com`, `portkey.ai`, `composio.dev`, `signoz.io`, `getmaxim.ai`, `appsmith.com`, `hoppscotch.io`, `hasura.io`, `raga.ai`, `100ms.live`, `chatwoot.com`, `keploy.io`, `frappe.io`, `plane.so`, `tooljet.com`, `zerodha.com`, `razorpay.com`, `postman.com`), `Email Lab` queries live HTTPS **PyPI JSON**, **npm registry**, and **GitHub commit author headers** (filtering `noreply` addresses and supporting prefix author-handle attribution such as `nehagup -> Neha Gupta` on `keploy.io`) backed by a bounded `64`-domain LRU+TTL (`600s`) cache, whole-token founder attribution, `{first}{last}@{domain}` + dotted/initial pattern inference, exact `source_url`, `why_belongs`, and strict label separation across **public corporate addresses** (`public_disclosed`), **public personal addresses** (`public_disclosed_personal`), and **team-only pattern guesses** (`pattern_guess`). Closed-source/arbitrary domains display `"Pattern & DNS Only"`, and `EmailLabView` exposes the **4-bucket classification summary** (`Publicly Found`, `Pattern-Based Guess`, `Unsupported`, `Actually Checked vs Delivery Unconfirmed`). Separately, our pre-recorded **10-startup canary benchmark** tests `EHLO` + `MAIL FROM:<>` + `RCPT TO` (`NEVER calling DATA`): offline non-blocked port-25 runs saw **4 non-catch-all domains** accept `5` founder addresses (`250 OK` at probe time, delivery unconfirmed; wrong guesses `550`), **5 catch-all domains** (`250`), and **1** public Gmail; hosted AWS EC2 reports `probe_blocked` cleanly.
- **50-Startup Source URL & Excerpt-Verified HTML Screening (`backend/scripts/verify_source_urls.py` -> `data/source_content_audit.json`):** Filters `403`/`404`/redirect mismatches, enforces brand context and strips `"Related Startup Deep Dives"` / `"Similar startups"` recommendation tails as well as VC-office footers, stores separate per-component URL+excerpt metadata for city/stage, and enforces `100%` token-in-excerpt alignment across **50 curated startups** (`37` Bengaluru, `4` Mumbai, `3` Pune, `2` Hyderabad, `2` Chennai, `1` New Delhi, `1` Thrissur): **`49 / 50` records map `field_sources`** (`49 / 49` pass founder+role co-location; **`46 / 50`** pass full **`4/4`** HTML screening; **`3 / 50`** pass partial **`3/4`** [`Murf AI`, `Hoppscotch`, `NuPlay AI`]; **`1 / 50`** remains intentional URL-only control [`Neysa`]; **`human_reviewed_count = 0`**). Screening confirms HTML keyword co-occurrence only, not factual proof of every qualitative claim.
- **Dataset Audit (`backend/scripts/audit_dataset.py` -> `data/dataset_audit_report.json`):** Measured HTTP `200` homepage reachability on **`47 / 50`** startups (`Sprinto` `403`, `Scapia` `403`, `DevRev` `429` use HTTP-200 investor/GitHub/docs URLs), **`0`** host redirect mismatches, DNS `MX`/`SPF`/`DMARC` valid on **`50 / 50`** domains (`43` Google Workspace, `4` Microsoft 365, `1` Proofpoint, `2` Custom/Other MX), and **`5 / 50`** homepages exposing public team `mailto:` aliases (`Plum`, `Jar`, `Dukaan`, `ToolJet`, `smallcase`).
- **Walkthrough, Multi-CV Error Analysis, Blind Eval Export & Live Ollama Diagnostics (`run_sample_walkthrough.py`, `evaluate_ranking_profiles.py`, `export_blind_eval_packet.py`, `score_blind_eval.py`, `run_ollama_smoke.py`):**
  - `RANKING_EVAL_REPORT.md` reports self-authored internal diagnostics across `6` archetypes (`5` constrained + `1` sparse control) on all `50` startups (`Hybrid MiniLM` mean `P@5 0.80 / NDCG 0.84` vs. `TF-IDF` `0.76 / 0.83` vs. `BM25-only` `0.52 / 0.60`), plus **Paired Failure & Contrast Analysis** explaining why mixed generic stack tokens (`React.js`, `TypeScript`, `Docker`, `Open Source`) saturate over `FinTech` intent on Profile #2 (`Hybrid 1/5 NDCG 0.34` vs `TF-IDF 2/5 0.55`).
  - `BLIND_EVAL_PACKET.md` + `data/blind_eval_template.json` ship **`6` held-out anonymized CVs (`33` hash-shuffled pooled startup pairs)** awaiting two independent human raters (`human_rated_count = 0`), scored reproducibly via `backend/scripts/score_blind_eval.py`.
  - `OLLAMA_SMOKE_REPORT.md` logs local CPU-only smoke checks (`1 / 3` accepted / `1 / 2` under extended `120s` headroom; hosted EC2 demo defaults to deterministic `grounded-nlg` template drafting with `ollama_reachable: false`).

---

## AI Coding Assistants Used

- Built iteratively using **Antigravity** (primary implementation & audit assistant) and **OpenAI Codex** (independent technical review, edge-case identification, and submission-readiness audits).

---

## Quick Start & Tests

### Local Dev
1. `cd backend && pip install -r requirements.txt && cd .. && uvicorn backend.app.main:app --reload --port 8000`
   - **Fast offline/cold startup:** Loads `all-MiniLM-L6-v2` only when cached locally (`HF_HOME`), else falls back cleanly to `tfidf-cosine` with zero download retries.
2. `cd frontend && npm ci && npm run build` (uses `vite.config.cjs` + `tsc --noEmit`) or `npm run dev`
3. Backend tests: `pytest -v backend/tests/test_reachmap.py` (**26 tests**)
4. Frontend tests & type-check: `cd frontend && npm run lint && npm test` (**`tsc --noEmit` + 8 Node tests**)

### Docker, Reverse Proxy & CI (`REACHMAP_PUBLIC_DEMO_MODE=1`, non-root `appuser`)
```bash
./deploy/deploy_prod.sh
```
- [deploy/deploy_prod.sh](deploy/deploy_prod.sh) builds with `REACHMAP_GIT_SHA=$(git rev-parse --short HEAD)` and runs `check_hosted_health.py` against **both** `http://127.0.0.1:7860` **and** the public HTTPS URL `https://vatsal-reachmap.13-205-173-135.sslip.io` (`--expect-commit`, `--expect-embedding-mode all-MiniLM-L6-v2`, `--verify-rank` calling `POST /api/matches`, and `--verify-live-oss`).
- Binds strictly to `127.0.0.1:7860:7860` behind [deploy/Caddyfile](deploy/Caddyfile).
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs offline `pytest`, `npm run lint`, `npm test`, `npm run build`, Playwright E2E + **automated WCAG 2.0/2.1 Level A/AA (`axe-core`) and keyboard focus checks** across desktop and `390×844` / `320×568` mobile viewports, `docker build` + live container MiniLM smoke test, plus `hosted-health-smoke` on `push` to `main`, `workflow_dispatch`, and daily schedule against the live public HTTPS deployment (with optional `EC2_SSH_KEY` auto-deploy support). Automated `axe-core` + keyboard checks do **not** replace full manual/screen-reader WCAG conformance audits.
