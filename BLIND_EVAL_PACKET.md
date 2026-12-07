# ReachMap — Blind Held-Out Human Evaluation Packet

> **Status:** `awaiting_independent_human_raters` (`human_rated_count = 0`).
> **Purpose:** Obtain unbiased, blind relevance ratings (`0`, `1`, `2`) from two independent reviewers on 6 held-out candidate CVs (disjoint from internal diagnostic fixtures).
> **Blinding protocol:** Candidates per CV merge Top-5 outputs from Hybrid (`all-MiniLM-L6-v2` + BM25 + affinity) and TF-IDF fallback, then appear in deterministic hash-shuffled order with ranker identities and internal scores hidden.

## Scoring Rubric
- **`0` — Not relevant:** Role focus, tech stack, or domain mismatches the candidate CV.
- **`1` — Plausible outreach:** Reasonable secondary or adjacent engineering fit worth considering.
- **`2` — Strong founder target:** Direct product, technical stack, and geography/track match.

## How to Complete & Score
1. Two reviewers independently fill `blind_eval_template.json` (`rater_a` and `rater_b` integers `0 | 1 | 2`).
2. Run: `python backend/scripts/score_blind_eval.py data/blind_eval_template.json`

## blind_cv_01: LLM Observability & Evaluation Intern (Bengaluru)
- **CV Summary:** Aarav Kulkarni · Bengaluru · B.Tech Computer Science · Built automated prompt regression harness, semantic faithfulness metrics, RAG tracer, Python, FastAPI, LangChain, TypeScript, React, PostgreSQL.
- **Shipped:** Shipped multi-turn agent trace evaluator and RAG latency profiler.
- **Interests:** AI developer tools, LLM reliability, early-stage teams in Bengaluru.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_01_item_01` | **Gushwork** (`gushwork.ai` · AI Agents for B2B Growth) | Bengaluru | Nayrhit Bhattacharya (Co-Founder) | Autonomous AI marketing and search-visibility agents helping B2B companies capture leads across AI search engines. (`Python, FastAPI, React.js, Playwright, RAG, AI Agents`) | ___ | ___ |
| `blind_cv_01_item_02` | **LimeChat** (`limechat.ai` · Conversational AI & Commerce) | Bengaluru | Aniket Bajpai (Co-Founder) | Level-3 conversational AI shopping and support agents powering WhatsApp and web workflows for D2C brands in India. (`Python, FastAPI, React.js, LLMs, RAG, PostgreSQL`) | ___ | ___ |
| `blind_cv_01_item_03` | **DevRev** (`devrev.ai` · Agentic CRM & Enterprise AI) | Bengaluru | Dheeraj Pandey (Co-Founder & CEO) | AI-native CRM and customer-support platform connecting product engineering telemetry directly with user conversations. (`Go, Python, TypeScript, React.js, PostgreSQL, RAG`) | ___ | ___ |
| `blind_cv_01_item_04` | **Maxim AI** (`getmaxim.ai` · AI Evaluation & Observability) | Bengaluru | Vaibhavi Gangwar (Co-Founder & CEO) | End-to-end simulation, evaluation, and observability platform for shipping reliable multi-agent and RAG applications. (`Python, TypeScript, Go, React.js, LLM Evals, LLM-as-Judge`) | ___ | ___ |
| `blind_cv_01_item_05` | **RagaAI** (`raga.ai` · AI Testing & Safety) | Bengaluru | Gaurav Agarwal (Founder & CEO) | Automated AI testing, agent debugging, and safety evaluation platform that catches hallucinations, data drift, and failure modes. (`Python, PyTorch, FastAPI, React.js, LLM Evals, AI Agents`) | ___ | ___ |
| `blind_cv_01_item_06` | **Dukaan** (`mydukaan.io` · E-Commerce SaaS & AI) | Bengaluru | Suumit Shah (Founder & CEO) | High-speed e-commerce storefront platform and AI support automation stack empowering Indian SMBs and D2C brands. (`Python, React.js, Node.js, PostgreSQL, RAG, LLMs`) | ___ | ___ |

## blind_cv_02: UPI & Lending Ledger Backend Engineer (Bengaluru)
- **CV Summary:** Divya Nair · Bengaluru · 2 years experience in FinTech payments · Designed idempotent UPI webhook reconciliation, KYC onboarding workflows, payment gateway settlements, Go, Java, PostgreSQL, Kafka, Redis.
- **Shipped:** Led merchant payout reconciliation handling 120k daily UPI transactions.
- **Interests:** FinTech infrastructure, payments, wealth or credit platforms in Bengaluru.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_02_item_01` | **Scapia** (`scapia.cards` · Consumer FinTech & Travel) | Bengaluru | Anil Goteti (Founder & CEO) | Travel-focused co-branded credit card and mobile rewards platform offering zero-forex spend and instant travel booking. (`Kotlin, Flutter, Python, Java, PostgreSQL, Microservices`) | ___ | ___ |
| `blind_cv_02_item_02` | **Razorpay** (`razorpay.com` · FinTech & Payments Infrastructure) | Bengaluru | Harshil Mathur (Co-Founder & CEO) | Full-stack payments, banking, and AI checkout infrastructure powering Indian internet startups and enterprises. (`Go, Python, Java, React.js, PostgreSQL, Kafka`) | ___ | ___ |
| `blind_cv_02_item_03` | **Cashfree Payments** (`cashfree.com` · Payments & Banking APIs) | Bengaluru | Akash Sinha (Co-Founder & CEO) | Indian payment gateway, UPI stack, bulk payouts API, and agentic payments infrastructure for businesses. (`Java, Python, Go, REST APIs, SQL, PostgreSQL`) | ___ | ___ |
| `blind_cv_02_item_04` | **CRED** (`cred.club` · Consumer FinTech & Payments) | Bengaluru | Kunal Shah (Founder & CEO) | Bengaluru members-only fintech platform spanning credit card bill payments, UPI, credit, and spend intelligence. (`Java, Kotlin, Go, Python, TypeScript, React.js`) | ___ | ___ |
| `blind_cv_02_item_05` | **Setu** (`setu.co` · FinTech & API Infrastructure) | Bengaluru | Sahil Kini (Co-Founder) | API infrastructure powering India Stack integrations—UPI payments, Account Aggregator, BBPS, and financial data pipes. (`Go, Python, PostgreSQL, REST APIs, Docker, Microservices`) | ___ | ___ |

## blind_cv_03: Open-Source Workflow & Self-Hosted Tooling Engineer (Hyderabad / Remote)
- **CV Summary:** Karthik Reddy · Hyderabad · Full-Stack Open-Source Contributor · Maintained Kanban issue tracker UI and internal workflow webhooks in TypeScript, React.js, Next.js, Node.js, PostgreSQL, Docker.
- **Shipped:** Built self-hosted drag-and-drop project sprint board and webhook automations.
- **Interests:** Open-source engineering productivity, remote-friendly product startups.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_03_item_01` | **ToolJet** (`tooljet.com` · Open-Source Low-Code & Internal Tools) | Bengaluru | Navaneeth PK (Founder & CEO) | Open-source AI-native low-code platform connecting PostgreSQL, REST APIs, and React builders for internal apps. (`TypeScript, React.js, Node.js, PostgreSQL, Docker, REST APIs`) | ___ | ___ |
| `blind_cv_03_item_02` | **Plane** (`plane.so` · Open-Source Project Management) | Hyderabad | Vamsi Kurama (Founder & CEO) | Open-source project management, cycles, docs, and AI agent workspace built as an extensible Jira and Linear alternative. (`TypeScript, React.js, Python, Django, PostgreSQL, Docker`) | ___ | ___ |
| `blind_cv_03_item_03` | **Appsmith** (`appsmith.com` · Open-Source Developer Tools) | Bengaluru | Abhishek Nayak (Co-Founder & CEO) | Open-source low-code platform enabling engineering teams to build custom internal dashboards, admin panels, and AI workflows. (`React.js, TypeScript, Java, REST APIs, PostgreSQL, Docker`) | ___ | ___ |
| `blind_cv_03_item_04` | **Hoppscotch** (`hoppscotch.io` · Open-Source API Tooling) | Thrissur | Liyas Thomas (Founder & CEO) | Open-source, blazing-fast API development ecosystem and lightweight browser/desktop alternative to Postman. (`TypeScript, Vue, React.js, Rust, REST APIs, GraphQL`) | ___ | ___ |
| `blind_cv_03_item_05` | **Dukaan** (`mydukaan.io` · E-Commerce SaaS & AI) | Bengaluru | Suumit Shah (Founder & CEO) | High-speed e-commerce storefront platform and AI support automation stack empowering Indian SMBs and D2C brands. (`Python, React.js, Node.js, PostgreSQL, RAG, LLMs`) | ___ | ___ |

## blind_cv_04: Cloud Backup, Kubernetes & SOC2 Infrastructure Engineer (Pune)
- **CV Summary:** Sneha Joshi · Pune · Site Reliability & Security Engineer · Implemented encrypted S3/Kubernetes snapshot pipelines, SOC2 evidence collectors, IAM policy checks, Go, Python, Kubernetes, Docker, PostgreSQL.
- **Shipped:** Automated cross-region Kubernetes backup verification and SOC2 audit controls.
- **Interests:** Cloud security, enterprise data resilience, observability startups.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_04_item_01` | **Razorpay** (`razorpay.com` · FinTech & Payments Infrastructure) | Bengaluru | Harshil Mathur (Co-Founder & CEO) | Full-stack payments, banking, and AI checkout infrastructure powering Indian internet startups and enterprises. (`Go, Python, Java, React.js, PostgreSQL, Kafka`) | ___ | ___ |
| `blind_cv_04_item_02` | **Druva** (`druva.com` · Cloud Data Security & Resilience) | Pune | Jaspreet Singh (Founder & CEO) | Cloud-native SaaS data resilience, enterprise backup, ransomware recovery, and AI endpoint protection founded in Pune. (`Python, Go, C++, Docker, Kubernetes, PostgreSQL`) | ___ | ___ |
| `blind_cv_04_item_03` | **Sprinto** (`sprinto.com` · Security & Compliance SaaS) | Bengaluru | Girish Redekar (Co-Founder & CEO) | Automated security compliance platform helping cloud companies achieve SOC 2, ISO 27001, and GDPR readiness continuously. (`Node.js, TypeScript, React.js, Python, PostgreSQL, REST APIs`) | ___ | ___ |
| `blind_cv_04_item_04` | **Last9** (`last9.io` · Observability & Reliability) | Pune | Nishant Modak (Founder & CEO) | High-cardinality telemetry and reliability platform built for large-scale distributed systems and AI workloads. (`Go, Python, OpenTelemetry, PostgreSQL, ClickHouse, Docker`) | ___ | ___ |
| `blind_cv_04_item_05` | **TrueFoundry** (`truefoundry.com` · AI Infrastructure & LLMOps) | Bengaluru | Nikunj Bajaj (Co-Founder & CEO) | Enterprise AI gateway and ML deployment platform helping teams ship LLMs, RAG pipelines, and microservices securely on any cloud. (`Python, FastAPI, Docker, Kubernetes, PyTorch, LLM Gateway`) | ___ | ___ |
| `blind_cv_04_item_06` | **Setu** (`setu.co` · FinTech & API Infrastructure) | Bengaluru | Sahil Kini (Co-Founder) | API infrastructure powering India Stack integrations—UPI payments, Account Aggregator, BBPS, and financial data pipes. (`Go, Python, PostgreSQL, REST APIs, Docker, Microservices`) | ___ | ___ |

## blind_cv_05: Enterprise Voice Bot & Contact Center ML Engineer (Chennai / Bengaluru)
- **CV Summary:** Vikram Sundaram · Chennai · ML Systems Engineer · Trained ASR barge-in detection and multilingual call-center voice agents in Python, PyTorch, FastAPI, WebRTC, and streaming audio transformers.
- **Shipped:** Reduced turn-taking latency by 35% on enterprise customer-support voice bots.
- **Interests:** Conversational voice AI and enterprise customer automation startups.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_05_item_01` | **TrueFoundry** (`truefoundry.com` · AI Infrastructure & LLMOps) | Bengaluru | Nikunj Bajaj (Co-Founder & CEO) | Enterprise AI gateway and ML deployment platform helping teams ship LLMs, RAG pipelines, and microservices securely on any cloud. (`Python, FastAPI, Docker, Kubernetes, PyTorch, LLM Gateway`) | ___ | ___ |
| `blind_cv_05_item_02` | **Smallest.ai** (`smallest.ai` · Voice AI & Speech Models) | Pune | Sudarshan Kamath (Founder & CEO) | Ultra-low-latency text-to-speech and enterprise voice AI agents built on proprietary compact speech models. (`Python, PyTorch, FastAPI, Voice AI, Streaming APIs, WebSockets`) | ___ | ___ |
| `blind_cv_05_item_03` | **Uniphore** (`uniphore.com` · Enterprise Conversational & Voice AI) | Chennai | Umesh Sachdev (Co-Founder & CEO) | Enterprise Business AI Cloud and multimodal conversational voice AI platform founded out of Chennai. (`Python, PyTorch, Voice AI, LLMs, NLP, Kubernetes`) | ___ | ___ |
| `blind_cv_05_item_04` | **Observe.AI** (`observe.ai` · Agentic CX & Speech AI) | Bengaluru | Swapnil Jain (Co-Founder & CEO) | Agentic contact center AI platform combining domain-tuned LLMs, ASR, and automated customer workflows. (`Python, PyTorch, FastAPI, React.js, LLMs, NLP`) | ___ | ___ |
| `blind_cv_05_item_05` | **Sarvam AI** (`sarvam.ai` · Foundation Models & Indic AI) | Bengaluru | Pratyush Kumar (Co-Founder & CEO) | Full-stack generative AI platform building sovereign foundation models, voice agents, and Indic language infrastructure for India. (`Python, PyTorch, LLMs, Voice AI, Multilingual NLP, Distributed Training`) | ___ | ___ |
| `blind_cv_05_item_06` | **Murf AI** (`murf.ai` · Generative Voice & Audio AI) | Bengaluru | Ankur Edkie (Co-Founder & CEO) | Studio-grade AI voice synthesis and dubbing platform used by product teams, educators, and global enterprises. (`Python, PyTorch, React.js, Audio AI, FastAPI, Docker`) | ___ | ___ |

## blind_cv_06: API Regression Testing & Quality Engineering (Bengaluru)
- **CV Summary:** Nidhi Verma · Bengaluru · Backend & QA Automation Engineer · Built eBPF network traffic capture replay, automated contract tests, Playwright cross-browser runners, Go, TypeScript, Playwright, Docker, CI/CD.
- **Shipped:** Created deterministic API record-replay test runner integrated into GitHub Actions.
- **Interests:** Developer testing automation, browser QA, and API quality tooling.

| Blind ID | Startup | HQ | Founder & Target Role | Stack / Domain Summary | Rater A (0/1/2) | Rater B (0/1/2) |
|---|---|---|---|---|---|---|
| `blind_cv_06_item_01` | **Keploy** (`keploy.io` · Open-Source API Testing & Quality) | Bengaluru | Neha Gupta (Co-Founder & CEO) | Open-source developer tool that records real API traffic and turns it into replayable regression tests and mocks. (`Go, TypeScript, Python, Docker, Kubernetes, CI/CD`) | ___ | ___ |
| `blind_cv_06_item_02` | **Appsmith** (`appsmith.com` · Open-Source Developer Tools) | Bengaluru | Abhishek Nayak (Co-Founder & CEO) | Open-source low-code platform enabling engineering teams to build custom internal dashboards, admin panels, and AI workflows. (`React.js, TypeScript, Java, REST APIs, PostgreSQL, Docker`) | ___ | ___ |
| `blind_cv_06_item_03` | **Postman** (`postman.com` · API Platform & Developer Tools) | Bengaluru | Abhinav Asthana (Co-Founder & CEO) | World's leading API platform born in Bengaluru—powering API design, automated testing, mock servers, and AI agent API workflows. (`JavaScript, TypeScript, Node.js, React.js, REST APIs, Docker`) | ___ | ___ |
| `blind_cv_06_item_04` | **BrowserStack** (`browserstack.com` · Testing Infrastructure & DevTools) | Mumbai | Ritesh Arora (Co-Founder & CEO) | Cloud web & mobile testing infrastructure running Playwright, Selenium, and AI test-automation suites across real devices. (`Python, Playwright, Selenium, JavaScript, Docker, Linux`) | ___ | ___ |
| `blind_cv_06_item_05` | **SigNoz** (`signoz.io` · Open-Source Observability) | Bengaluru | Pranay Prateek (Co-Founder & CEO) | Open-source, OpenTelemetry-native APM, logs, traces, and metrics platform built as a modern alternative to Datadog. (`Go, React.js, TypeScript, ClickHouse, OpenTelemetry, Docker`) | ___ | ___ |

