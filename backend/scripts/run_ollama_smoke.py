"""Live end-to-end smoke check against a running local Ollama instance (zero cloud API keys).

Executes real HTTP requests to OLLAMA_BASE_URL (default http://localhost:11434) using
ReachMap's production `generate_cold_email(..., use_ollama=True)` + strict anchored
`Subject:` + required-hook + token/metric validation gate, recording exact measured
results and limitations to `OLLAMA_SMOKE_REPORT.md`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import SAMPLE_PROFILES_PATH  # noqa: E402
from app.cv_parser import parse_profile_facts  # noqa: E402
from app.email_generator import generate_cold_email  # noqa: E402
from app.matcher import HybridStartupMatcher  # noqa: E402
from app.schemas import UserProfile  # noqa: E402

OUT_PATH = ROOT_DIR / "OLLAMA_SMOKE_REPORT.md"


def main() -> None:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "mistral:latest")

    try:
        r = httpx.get(f"{base_url}/api/tags", timeout=2.0)
        r.raise_for_status()
        installed = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception as exc:
        print(f"Ollama unavailable at {base_url}: {exc}")
        sys.exit(1)

    if model not in installed and installed:
        model = installed[0]

    samples = json.loads(SAMPLE_PROFILES_PATH.read_text(encoding="utf-8"))
    s0 = samples[0]
    facts = parse_profile_facts(s0["cv_text"], s0["shipped_answer"], s0["interests_answer"])
    profile = UserProfile(
        id="prof_ollama_smoke",
        cv_text=s0["cv_text"],
        shipped_answer=s0["shipped_answer"],
        interests_answer=s0["interests_answer"],
        extracted=facts,
        created_at="2026-12-06T00:00:00Z",
    )

    matcher = HybridStartupMatcher(auto_download_embeddings=False, embedding_mode="tfidf")
    ranked = matcher.rank(profile)
    targets = [ranked[0], next(m for m in ranked if m.startup.id == "sarvam-ai")]

    # Pre-warm model cleanly (unload competing models first if needed) before timing ReachMap's 45s timeout path
    for m_other in installed:
        if m_other != model:
            try:
                httpx.post(f"{base_url}/api/generate", json={"model": m_other, "keep_alive": 0}, timeout=10.0)
            except Exception:
                pass
    httpx.post(
        f"{base_url}/api/generate",
        json={"model": model, "prompt": "Say OK", "stream": False, "keep_alive": "5m"},
        timeout=60.0,
    )

    test_cases = [
        ("Maxim AI (Interactive 45s cap)", ranked[0], 45.0),
        ("Maxim AI (Extended 120s CPU)", ranked[0], 120.0),
        ("Sarvam AI (Extended 120s CPU)", next(m for m in ranked if m.startup.id == "sarvam-ai"), 120.0),
    ]

    rows: list[dict] = []
    for label, m, budget_s in test_cases:
        t0 = time.perf_counter()
        draft = generate_cold_email(
            profile=profile,
            match=m,
            angle="founder_chat",
            use_ollama=True,
            ollama_base_url=base_url,
            ollama_model=model,
            ollama_timeout_seconds=budget_s,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        fb_reason = draft.grounding.fallback_reason or ("accepted" if draft.generator_mode.startswith("ollama") else "none")
        rows.append(
            {
                "label": label,
                "company": m.startup.company,
                "founder": m.startup.founder.name,
                "budget_s": budget_s,
                "generator_mode": draft.generator_mode,
                "fallback_reason": fb_reason,
                "elapsed_ms": elapsed_ms,
                "subject": draft.subject,
                "body": draft.body,
                "check_status": draft.grounding.check_label,
                "caution": draft.grounding.qualitative_caution,
            }
        )
        print(
            f"{label:32} | mode={draft.generator_mode:23} | reason={fb_reason:22} | "
            f"{elapsed_ms:7.1f}ms | {draft.grounding.check_label}"
        )

    # Unload model cleanly so system memory stays free after test
    try:
        httpx.post(f"{base_url}/api/generate", json={"model": model, "keep_alive": 0}, timeout=10.0)
    except Exception:
        pass

    accepted_count = sum(1 for r in rows if r["generator_mode"].startswith("ollama"))
    ext_rows = [r for r in rows if r["budget_s"] > 60.0]
    ext_accepted = sum(1 for r in ext_rows if r["generator_mode"].startswith("ollama"))
    lines = [
        "# ReachMap — Live Local Ollama Smoke Test Report",
        "",
        f"> Executed against live local Ollama (`{base_url}`) with installed models `{', '.join(installed)}` (selected `{model}`, CPU `size_vram=0`).",
        f"> **Accepted LLM Pass Rate:** **`{ext_accepted} / {len(ext_rows)}`** under extended CPU timeout (`120.0s`, `num_ctx=1024`, `num_predict=240`), and **`{accepted_count} / {len(rows)}`** total across interactive `45.0s` UI cap + extended runs. Any timeout or validation rejection records a sanitized `fallback_reason` and serves deterministic `grounded-nlg`.",
        "",
        "| Run Case | Founder | Actual `generator_mode` | `fallback_reason` | Latency | Guard Outcome |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['label']} | {row['founder']} | `{row['generator_mode']}` | `{row['fallback_reason']}` | {row['elapsed_ms']:.1f} ms | {row['check_status']} |"
        )
    lines.append("")
    for row in rows:
        lines.extend(
            [
                f"## Draft for {row['label']} (`{row['generator_mode']}`)",
                f"- **Subject:** `{row['subject']}`",
                f"- **Fallback / Guard Status:** `{row['fallback_reason']}` · `{row['check_status']}`",
                f"- **Provenance Caution:** {row['caution']}",
                "",
                "```text",
                row["body"],
                "```",
                "",
            ]
        )
    OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote live report -> {OUT_PATH}")


if __name__ == "__main__":
    main()
