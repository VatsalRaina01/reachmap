# ReachMap — Curated Founder Outreach Studio for Indian Startups

ReachMap is an open-source, zero-API-key candidate-to-founder matching and cold-emailing prototype built for reaching out to a **curated dataset of 70 Indian startups across 9 cities**.

- **Live Hosted Demo:** https://vatsal-reachmap.13-205-173-135.sslip.io *(AWS EC2 `ap-south-1`, Docker + Caddy HTTPS; `/api/health` exposes live `deployed_commit`, `embedding_mode`, and `startups_count: 70`)*
- **GitHub Repository:** https://github.com/VatsalRaina01/reachmap
- **Methodology Google Doc:** https://docs.google.com/document/d/16CQyPbWs2XP8qSUDf-9r2GiBOMNxKmQT0omsM9LgpRU/edit *(public view link; 9 structured sections synced with the repo)*

---

## 60-Second Walkthrough (`Quick try -> rank -> inspect evidence -> draft -> track`)

Run locally with `uvicorn backend.app.main:app --port 7860` inside `reachmap/` (or open the live hosted demo):

1. **Quick try:** Upload a PDF resume or load synthetic **Sample 1** (`Aarav Mehta`).
2. **Rank:** View ranked startup founders in **People** (`Pool Index 56–97`, combining `all-MiniLM-L6-v2` + `BM25` + stack/city affinity).
3. **Inspect evidence:** Check **Dossier / Drawer -> Citations** (`4/4` automated HTML screening vs. unverified bio notices) and open **Email Lab** (`24` live OSS domains + `70` curated DNS/`security.txt` checks).
4. **Draft:** Generate deterministic outreach copy via **Start Template Drafts** / **Messages** (`Template mode · grounded-nlg`, `ollama_reachable: false` on hosted EC2).
5. **Track:** Log a simulated send in **Tracker** (`Simulated Outbox`) and clear workspace data with **Delete My Data**.

---

## Architecture

```mermaid
flowchart LR
    subgraph Input["1. Onboarding and Session Guard"]
        A["PDF Resume or Sample Profile"] --> B["CV Parser (Skills vs. Interests, 10 MB Cap)"]
        S["X-ReachMap-Session (24h SQLite TTL)"] -. isolates .-> B
    end

    subgraph Match["2. Matching and Source Screening"]
        D["70 Curated Startups (9 Cities, 52.9% Bengaluru)"] --> R["3-Signal Hybrid Ranker (MiniLM/TF-IDF + BM25 + Affinity, RRF k=60)"]
        B --> R
        C["Source Audit (66/70 4/4 HTML-Screened, human_reviewed_count=0)"] -. attaches citations .-> R
    end

    subgraph Email["3. Email Lab (Zero Outbound Sent)"]
        E1["24 OSS Domains (PyPI, npm, GitHub Commits)"]
        E2["All 70 Curated (MX/SPF/DMARC, security.txt, mailto:)"]
        E1 --> L["Strict Labels: Disclosed vs. Role Alias vs. Pattern Guess"]
        E2 --> L
        L --> P["Canary Probe (EC2 Port-25 probe_blocked; SMTP 250 != Delivery)"]
    end

    subgraph Outreach["4. Drafting and Tracking"]
        R --> M["Messages (Template Mode: grounded-nlg; Optional Local Ollama)"]
        L -. attaches contact status .-> M
        M --> T["Tracker (Simulated Outbox, Kanban, Delete My Data)"]
    end
```

---

## What Is Built Today (Scope, Discovery & Safety Boundaries)

- **Curated 70-startup dataset across 9 cities (`data/indian_startups.json`):** Bengaluru (`37`, `52.9%` — down from `74.0%`), Gurugram (`7`), Mumbai (`6`), Pune (`5`), Hyderabad (`4`), Noida (`4`), New Delhi (`3`), Chennai (`3`), and Thrissur (`1`).
- **Two-stage live email discovery (`backend/app/email_finder.py`):**
  - **24 OSS-indexed curated domains:** Live HTTPS queries against **PyPI JSON**, **npm registry maintainers**, and **GitHub commit author headers** (filtering `noreply` and Sentry `.ingest.` strings, bounded `128`-domain LRU+TTL cache).
  - **All 70 curated startups:** Live `dnspython` `MX`/`SPF`/`DMARC` plus peer-IP TOCTOU-checked `/.well-known/security.txt` and homepage `mailto:` lookups. Non-OSS curated startups (`46/70`) run site + DNS checks only; arbitrary external domains stay **`Pattern & DNS Only`**.
  - **Strict label isolation:** Separates **`Publicly Found Corporate`** (`public_disclosed`), **`Publicly Found Personal`** (`public_disclosed_personal`), **`Public Role / Company Alias`** (`public_role_alias`, e.g., `developers@cashfree.com` — never promoted to founder guesses), and **`Pattern-Based Guess`** (`pattern_guess`, founder address undisclosed).
- **Honesty & security boundaries:**
  - Heuristic CV parser labels extracted facts as **`"Suggested Facts (Confirm or Edit)"`**, leaves omitted cities blank, separates demonstrated skills from future interests, and omits unverified founder `bio`/`education`/`past_companies`/`interests` from ranking and drafts.
  - Default drafts use explicit deterministic templates (**`Template mode · grounded-nlg`**), not a live LLM call; simulated follow-ups are clearly marked `[Simulated Follow-Up Template]`.
  - Browser isolation uses per-visitor **`X-ReachMap-Session`** tokens (not user authentication) with `24h` SQLite TTL, `DELETE /api/session`, per-IP/session rate limits (`429`), `10 MB` streaming PDF caps (`413`), SSRF domain allowlisting, and disabled server SMTP on public demo hosts (`REACHMAP_PUBLIC_DEMO_MODE=1`).

---

## Direct Summary: Cost per 1,000 Founders

- **What runs free today (`$0` API fee):** Covers only the **`24` OSS-indexed curated startups + live DNS/`security.txt`/`mailto:` across the `70` curated startups** (`~1.8s/domain`). It **does not scale free to `1,000` arbitrary external leads**: closed-source companies lack OSS packages, hosted EC2 blocks outbound port `25` (`probe_blocked`), unautomated manual OSINT checks averaged **`~3.5 min/founder`** (~`58` human-hours per `1,000` leads), and even offline SMTP `250 OK` never proves inbox delivery.
- **Hosting infrastructure:** **`~$7–$9/month`** On-Demand AWS EC2 `ap-south-1` `t3.micro` + EBS + Elastic IP (outside Free Tier/credits).
- **Proposed commercial scaling options** *(not executed live; vendor pricing checked HTTP `200` on `2026-12-06`; assumes `1` address pattern checked per founder — checking `k` patterns scales credit usage `k×`)*:

| Option | Minimum Upfront Pack | Est. Credits Used / 1,000 Founders | Notes & Assumptions | Source |
|---|---|---|---|---|
| **Hybrid Waterfall (Reoon PAYG)** | **$11.90** (`10,000` non-expiring credits) | **~$0.42** (`~350` credits) | Prunes bad MX + non-catch-all free via DNS/canary first, then verifies an **assumed `35%`** catch-all slice *(assumption only; our pilot sample was `10` startups where `5/10` offline MX were catch-all)*. | [Reoon](https://emailverifier.reoon.com/) |
| **MillionVerifier (Full Bulk Verify)** | **$39.00** (`10,000` non-expiring credits) | **$3.90** (`1,000` credits) | Bulk-verifies all `1,000` candidates (`$3.90/1k`) without free pre-filtering. | [MillionVerifier](https://www.millionverifier.com/why-millionverifier/best-email-verification-prices/) |
| **NeverBounce (Full Bulk Verify)** | **$50.00** (`10,000` credits, `12-mo` expiry) | **$5.00** (`1,000` credits) | Commercial PAYG verification at `$5.00/1k`. | [NeverBounce](https://www.neverbounce.com/pricing) |
| **Hunter.io Starter (Finder + Verify)** | **$49.00/mo** (`2,000` monthly credits) | **$24.50** (`1,000` search credits) | Contact discovery + verification (`1` credit/search, `0.5`/verify); search credits are **not directly comparable** to verification-only packs above. | [Hunter.io](https://hunter.io/pricing/) |

---

## Reproducible Evidence & Internal Diagnostics

- **Dataset Reachability & DNS Audit ([`backend/scripts/audit_dataset.py`](backend/scripts/audit_dataset.py) -> `data/dataset_audit_report.json`):**
  - `67 / 70` company homepages returned HTTP `2xx/3xx` (`Sprinto` `403`, `Scapia` `403`, and `DevRev` `429` use HTTP-200 investor, GitHub, and docs URLs); `0` redirect host mismatches.
  - `70 / 70` domains have valid DNS `MX`, `SPF`, and `DMARC` (`57` Google Workspace, `8` Microsoft 365, `3` Custom/Other MX, `1` Proofpoint, `1` Zoho Mail); `9 / 70` homepages expose public team `mailto:` aliases.
- **Automated Source Passage Screening ([`backend/scripts/verify_source_urls.py`](backend/scripts/verify_source_urls.py) -> `data/source_content_audit.json`):**
  - `69 / 70` startups map per-field `field_sources` (`69 / 69` pass `<=250`-char founder+role co-location; **`66 / 70`** pass all **`4/4`** automated HTML keyword checks, including `20 / 20` non-Bengaluru additions; `3 / 70` pass `3/4` [`Murf AI`, `Hoppscotch`, `NuPlay AI`]; `1 / 70` [`Neysa`] remains intentional URL-only fallback).
  - **`human_reviewed_count = 0`** *(automated HTML screening checks keyword co-occurrence only, not manual factual review)*.
- **10-Startup Non-Sending ESMTP Canary Study (`data/founder_email_research.json`):**
  - Offline port-25 `EHLO` + `MAIL FROM:<>` + synthetic canary + target `RCPT TO` (`no DATA sent`) saw `4 / 10` non-catch-all domains reject the canary (`550`) and accept `5` founder addresses (`250 OK` at probe time, delivery unconfirmed), `5 / 10` catch-all domains (`canary=250`), and `1 / 10` public personal Gmail (`Hoppscotch`). Hosted AWS EC2 blocks port `25` cleanly (`probe_blocked`).
- **Internal Ranking Diagnostics vs. Blind Human Evaluation ([`RANKING_EVAL_REPORT.md`](RANKING_EVAL_REPORT.md) & [`BLIND_EVAL_PACKET.md`](BLIND_EVAL_PACKET.md)):**
  - Across `6` self-authored internal CV fixtures (`5` constrained + `1` sparse control) on all `70` startups, **mean `Precision@5` / `NDCG@5`** is **`0.80 / 0.85` for Hybrid (`all-MiniLM-L6-v2`)**, **`0.80 / 0.86` for `TF-IDF`**, and **`0.52 / 0.51` for `BM25-only`**.
  - **Cautious interpretation:** These numbers are **internal diagnostics only**, not blind human proof (`human_rated_count = 0`). Overall, `TF-IDF` (`NDCG 0.86`) matches or slightly edges `Hybrid` (`0.85`) on clean lexical profiles, while `Hybrid` raises mixed FinTech/Infra Profile #2 (`3/5` `NDCG 0.65` vs. `TF-IDF` `2/5` `0.55`).
  - [`backend/scripts/export_blind_eval_packet.py`](backend/scripts/export_blind_eval_packet.py) exports **`6` held-out anonymized CVs (`32` hash-shuffled pairs)** in `BLIND_EVAL_PACKET.md` + `data/blind_eval_template.json` awaiting two independent raters via [`backend/scripts/score_blind_eval.py`](backend/scripts/score_blind_eval.py).
- **Experimental Local Ollama (`OLLAMA_SMOKE_REPORT.md`):**
  - Local CPU-only `mistral:latest` smoke runs passed `1 / 3` (`1 / 2` accepted under `120s` cap; `45s` interactive cap triggers deterministic fallback cleanly). Hosted EC2 defaults to deterministic `grounded-nlg` (`ollama_reachable: false`).

---

## AI Coding Assistants Used

- **Antigravity:** Primary implementation, API/security hardening, Playwright E2E + `axe-core` accessibility automation, and AWS EC2/Docker deployment scripts.
- **OpenAI Codex:** Independent technical reviews, email-discovery edge cases, ranking validation analysis, and submission audits.

---

## Quick Start, Tests & Deployment

### Local Development
1. Backend: `cd backend && pip install -r requirements.txt && cd .. && uvicorn backend.app.main:app --reload --port 8000`
   *(Loads `all-MiniLM-L6-v2` only if cached under `HF_HOME`; otherwise falls back cleanly to `tfidf-cosine` with zero download retries.)*
2. Frontend: `cd frontend && npm ci && npm run build` (or `npm run dev`)
3. Backend tests (`27` tests): `python -m pytest -v backend/tests/test_reachmap.py`
4. Frontend lint & unit tests (`8` tests): `cd frontend && npm run lint && npm test`

### Docker, Reverse Proxy & CI
```bash
./deploy/deploy_prod.sh
```
- [`deploy/deploy_prod.sh`](deploy/deploy_prod.sh) binds `127.0.0.1:7860:7860` behind [`deploy/Caddyfile`](deploy/Caddyfile), reclaims stale image/cache layers on `20 GB` EBS hosts, stamps `REACHMAP_GIT_SHA`, and runs [`check_hosted_health.py`](backend/scripts/check_hosted_health.py) against both localhost and public HTTPS.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs `pytest`, `npm run lint`, `npm test`, `npm run build`, Playwright E2E + `axe-core` WCAG 2.0/2.1 A/AA & mobile (`390×844` / `320×568`) checks, Docker MiniLM smoke (`all-MiniLM-L6-v2` + `POST /api/matches`), and `hosted-health-smoke` (pinned EC2 SSH host-key verification + strict `--expect-commit`). Automated `axe-core` + keyboard checks do **not** replace full manual or screen-reader WCAG audits.
