# ReachMap — Live Local Ollama Smoke Test Report

> Executed against live local Ollama (`http://127.0.0.1:11434`) with installed models `phi:latest, mistral:latest` (selected `mistral:latest`, CPU `size_vram=0`).
> **Accepted LLM Pass Rate:** **`1 / 2`** under extended CPU timeout (`120.0s`, `num_ctx=1024`, `num_predict=240`), and **`1 / 3`** total across interactive `45.0s` UI cap + extended runs. Any timeout or validation rejection records a sanitized `fallback_reason` and serves deterministic `grounded-nlg`.

| Run Case | Founder | Actual `generator_mode` | `fallback_reason` | Latency | Guard Outcome |
|---|---|---|---|---|---|
| Maxim AI (Interactive 45s cap) | Vaibhavi Gangwar | `grounded-nlg` | `timeout_exceeded` | 45062.1 ms | Token & Metric Check Passed |
| Maxim AI (Extended 120s CPU) | Vaibhavi Gangwar | `grounded-nlg` | `grounding_rejected` | 40266.1 ms | Token & Metric Check Passed |
| Sarvam AI (Extended 120s CPU) | Pratyush Kumar | `ollama (mistral:latest)` | `accepted` | 64536.4 ms | Token & Metric Check Passed |

## Draft for Maxim AI (Interactive 45s cap) (`grounded-nlg`)
- **Subject:** `Quick note from a Bengaluru builder · Python`
- **Fallback / Guard Status:** `timeout_exceeded` · `Token & Metric Check Passed`
- **Provenance Caution:** Automated HTML token screening passed across founder, product_and_stack, stage_and_location; screening is keyword co-occurrence only—verify qualitative claims manually.

```text
Hi Vaibhavi,

I'm Aarav Mehta, a Computer Science builder from Sample Institute of Technology — B.E. Computer Science and Engineering (2022–2026) in Bengaluru. Looking at Maxim AI's public work in AI evaluation & observability, I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation.

On my end, promptGate: Multi-agent system with intent routing, hybrid retrieval (ChromaDB + BM25 via Reciprocal Rank Fusion), PII guardrails, sliding-window rate.

Would you be open to a quick 15-minute chat to learn more about what you're building at Maxim AI? Happy to share my resume or code links if helpful.

Best,
Aarav Mehta
```

## Draft for Maxim AI (Extended 120s CPU) (`grounded-nlg`)
- **Subject:** `Quick note from a Bengaluru builder · Python`
- **Fallback / Guard Status:** `grounding_rejected` · `Token & Metric Check Passed`
- **Provenance Caution:** Automated HTML token screening passed across founder, product_and_stack, stage_and_location; screening is keyword co-occurrence only—verify qualitative claims manually.

```text
Hi Vaibhavi,

I'm Aarav Mehta, a Computer Science builder from Sample Institute of Technology — B.E. Computer Science and Engineering (2022–2026) in Bengaluru. Looking at Maxim AI's public work in AI evaluation & observability, I noticed stack overlap with Python, TypeScript in my projects and an interest in AI evaluation.

On my end, promptGate: Multi-agent system with intent routing, hybrid retrieval (ChromaDB + BM25 via Reciprocal Rank Fusion), PII guardrails, sliding-window rate.

Would you be open to a quick 15-minute chat to learn more about what you're building at Maxim AI? Happy to share my resume or code links if helpful.

Best,
Aarav Mehta
```

## Draft for Sarvam AI (Extended 120s CPU) (`ollama (mistral:latest)`)
- **Subject:** `Discussion on AI Infrastructure Collaboration`
- **Fallback / Guard Status:** `accepted` · `Token & Metric Check Passed`
- **Provenance Caution:** Automated HTML token screening passed across founder, product_and_stack, stage_and_location, and recent_hook; screening is keyword co-occurrence only—verify qualitative claims manually.

```text
Looking at Sarvam AI's public work in foundation models & indic AI, I noticed stack overlap with Python, PyTorch in my projects and an interest in AI infrastructure. As a Computer Science and Engineering student at Sample Institute of Technology (2022–2026), I have developed a multi-agent system called PromptGate with intent routing, hybrid retrieval, PII guardrails, and sliding-window rate. I believe my skills in Python, TypeScript, JavaScript, Rust, C++, Java, and experience could be valuable for scaling sovereign Indian foundation models and voice-first enterprise AI agents across Indic languages. I would appreciate a 15-minute chat to discuss potential collaboration opportunities.

Best regards,
Aarav Mehta
```
