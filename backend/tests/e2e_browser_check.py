"""End-to-end headless Chromium browser + responsive layout verification for ReachMap.

Runs against a live ReachMap backend serving the built frontend bundle:
    python backend/tests/e2e_browser_check.py --base-url http://127.0.0.1:7860
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import urllib.request
from playwright.sync_api import Page, Route, sync_playwright

AXE_JS_PATH = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "node_modules" / "axe-core" / "axe.min.js"


def _assert_a11y(page: Page, route_label: str) -> None:
    """Run axe-core WCAG 2.0/2.1 Level A & AA audit on the active view."""
    assert AXE_JS_PATH.exists(), f"Missing axe-core bundle at {AXE_JS_PATH}; run npm ci in frontend/"
    if not page.evaluate("() => Boolean(window.axe)"):
        page.add_script_tag(path=str(AXE_JS_PATH))
    violations = page.evaluate(
        """async () => {
            const res = await window.axe.run(document, {
                runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }
            });
            return res.violations.map(v => ({
                id: v.id,
                impact: v.impact,
                help: v.help,
                nodes: v.nodes.slice(0, 4).map(n => ({
                    target: n.target,
                    summary: (n.failureSummary || '').slice(0, 180)
                }))
            }));
        }"""
    )
    if violations:
        raise AssertionError(f"[a11y {route_label}] WCAG A/AA violations: {json.dumps(violations, indent=2)}")


def _build_synthetic_pdf_bytes() -> bytes:
    """Create a minimal valid PDF 1.4 resume fixture parseable by pdfplumber."""
    lines = [
        "Priya Nair",
        "Bengaluru, India",
        "Skills: Python, TypeScript, React.js, FastAPI, Docker, LLM Evals",
        "Projects: EvalStream - Reduced inference latency by 30 percent.",
    ]
    stream_ops = ["BT", "/F1 11 Tf", "50 750 Td", "16 TL"]
    for idx, line in enumerate(lines):
        esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_ops.append(f"({esc}) Tj" if idx == 0 else f"T* ({esc}) Tj")
    stream_ops.append("ET")
    stream = "\n".join(stream_ops).encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def _assert_no_overflow(page: Page, viewport_label: str, route_label: str) -> None:
    metrics = page.evaluate(
        """() => {
            const innerW = window.innerWidth;
            const docW = document.documentElement.scrollWidth;
            const clipped = [];
            const els = document.querySelectorAll('main button, main input, main textarea, main select, main a, main code, header button');
            for (const el of els) {
                if (el.closest('.overflow-x-auto') || el.classList.contains('sr-only')) continue;
                const rect = el.getBoundingClientRect();
                if (rect.width <= 2 || rect.height <= 2) continue;
                const cs = getComputedStyle(el);
                if (rect.right > innerW + 2 || rect.left < -2) {
                    clipped.push({
                        tag: el.tagName,
                        text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 40),
                        left: Math.round(rect.left),
                        right: Math.round(rect.right),
                        innerW,
                    });
                }
                for (const child of el.querySelectorAll('svg')) {
                    const sr = child.getBoundingClientRect();
                    if (sr.width > 0 && (sr.right > innerW + 2 || (cs.overflowX === 'hidden' && sr.right > rect.right + 2))) {
                        clipped.push({
                            tag: el.tagName + '_SVG',
                            text: (el.innerText || '').trim().slice(0, 40),
                            left: Math.round(sr.left),
                            right: Math.round(sr.right),
                            innerW: Math.round(rect.right),
                        });
                    }
                }
            }
            for (const card of document.querySelectorAll('[data-testid="actionable-public-contact"], main .grid > div')) {
                const cRect = card.getBoundingClientRect();
                if (cRect.width <= 0 || cRect.height <= 0) continue;
                for (const child of card.querySelectorAll('code, button, a')) {
                    if (child.closest('.overflow-x-auto')) continue;
                    const cr = child.getBoundingClientRect();
                    if (cr.width <= 0 || cr.height <= 0) continue;
                    if (cr.right > cRect.right + 2 || cr.left < cRect.left - 2) {
                        clipped.push({
                            tag: 'CARD_' + child.tagName,
                            text: (child.innerText || '').trim().slice(0, 40),
                            left: Math.round(cr.left),
                            right: Math.round(cr.right),
                            innerW: Math.round(cRect.right),
                        });
                    }
                }
            }
            return { innerW, docW, clipped };
        }"""
    )
    if metrics["docW"] > metrics["innerW"] + 1:
        raise AssertionError(
            f"[{viewport_label} {route_label}] Horizontal overflow: scrollWidth={metrics['docW']} > innerWidth={metrics['innerW']}"
        )
    if metrics["clipped"]:
        raise AssertionError(
            f"[{viewport_label} {route_label}] Clipped controls past viewport edge: {metrics['clipped'][:3]}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Playwright E2E + responsive regression suite for ReachMap")
    parser.add_argument("--base-url", default="http://127.0.0.1:7860", help="Base URL of live ReachMap server")
    parser.add_argument(
        "--live-oss-check",
        action="store_true",
        help="Also run unmocked live PyPI network lookup on truefoundry.com (disabled in deterministic CI)",
    )
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    with urllib.request.urlopen(f"{base_url}/api/health", timeout=10) as resp:
        health = json.loads(resp.read().decode("utf-8"))
    assert health.get("status") == "ok", f"Unexpected /api/health payload: {health}"
    expected_commit = str(health.get("deployed_commit", ""))

    # Verify root HTML also exposes SSR commit metadata header + meta tag
    with urllib.request.urlopen(f"{base_url}/", timeout=10) as root_resp:
        header_commit = root_resp.headers.get("X-ReachMap-Commit", "")
        root_html = root_resp.read().decode("utf-8", errors="ignore")
    if expected_commit and expected_commit != "unknown":
        assert header_commit == expected_commit, f"X-ReachMap-Commit mismatch: {header_commit} vs {expected_commit}"
        assert f'content="{expected_commit}"' in root_html, "Missing <meta name='reachmap-commit'> in root HTML"

    console_errors: list[str] = []
    page_errors: list[str] = []
    http_errors: list[str] = []

    with sync_playwright() as p:
        launch_kwargs: dict[str, object] = {"headless": True}
        if exe := os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
            launch_kwargs["executable_path"] = exe
        browser = p.chromium.launch(**launch_kwargs)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on(
            "response",
            lambda r: http_errors.append(f"{r.status} {r.url}")
            if r.url.startswith(base_url) and r.status >= 400
            else None,
        )

        # 1. Landing, Skip-Link keyboard focus & visible build commit badge
        print("[E2E] Step 1: Landing + commit badge + a11y", flush=True)
        page.goto(base_url, wait_until="networkidle")
        page.get_by_text("Full-Stack & AI Systems Grad (Bengaluru)").wait_for(timeout=15000)
        if expected_commit and expected_commit != "unknown":
            badge = page.get_by_test_id("deployed-commit-badge")
            badge.wait_for(timeout=10000)
            assert expected_commit in (badge.inner_text() or ""), f"Commit badge mismatch: {badge.inner_text()}"

        # Keyboard focus order check: Tab hits Skip link first, then Sidebar & Nav controls cleanly
        page.keyboard.press("Tab")
        first_focus = page.evaluate("() => ({ tag: document.activeElement?.tagName, text: (document.activeElement?.innerText || '').trim(), href: document.activeElement?.getAttribute('href') })")
        assert first_focus["href"] == "#main-content", f"Expected skip-link as first Tab stop, got {first_focus}"
        seen_focus: list[str] = []
        for _ in range(10):
            page.keyboard.press("Tab")
            info = page.evaluate("() => (document.activeElement?.getAttribute('aria-label') || document.activeElement?.innerText || document.activeElement?.tagName || '').trim().slice(0, 40)")
            if info:
                seen_focus.append(info)
        assert any("Email Finder Lab" in s or "Sample / CV" in s for s in seen_focus), f"Keyboard Tab order skipped expected navigation controls: {seen_focus}"
        _assert_a11y(page, "onboarding")

        # 2. Real PDF Upload -> parsed facts preview -> Find & Rank Founders
        print("[E2E] Step 2: PDF upload + rank", flush=True)
        pdf_bytes = _build_synthetic_pdf_bytes()
        page.locator("#resume-pdf-input").set_input_files(
            {"name": "priya_nair_cv.pdf", "mimeType": "application/pdf", "buffer": pdf_bytes}
        )
        page.get_by_text("Priya Nair").first.wait_for(timeout=15000)
        page.get_by_text("FastAPI").first.wait_for(timeout=10000)
        page.get_by_role("button", name="Find & Rank Founders").click()
        page.wait_for_url("**/#/people", timeout=20000)
        page.get_by_text("Top 5 startup founder matches").wait_for(timeout=15000)

        # 3. Switch via Sidebar to Onboarding -> load Sample 1 -> #/people
        page.locator('button[aria-label="Edit Background & CV"]').click()
        page.wait_for_url("**/#/onboarding", timeout=10000)
        page.get_by_role("button", name="Full-Stack & AI Systems Grad (Bengaluru)").click()
        page.wait_for_url("**/#/people", timeout=20000)
        page.get_by_text("Top 5 startup founder matches").wait_for(timeout=15000)
        live_msg = page.locator('[role="status"][aria-live="polite"]').first.inner_text()
        assert "Ranked 70" in live_msg or "people" in live_msg.lower(), f"Missing screen-reader live announcement: {live_msg!r}"
        _assert_a11y(page, "people-table")

        # 4. Inspect ProfileDrawer via Inspect button -> verify focus moves into dialog & closes with Escape
        page.locator('button[aria-label^="Inspect "]').first.click()
        dialog = page.locator('[role="dialog"]')
        dialog.wait_for(timeout=10000)
        in_dialog = page.evaluate("() => Boolean(document.activeElement?.closest('[role=\"dialog\"]'))")
        assert in_dialog, "Opening ProfileDrawer did not move focus inside the dialog"
        _assert_a11y(page, "people-drawer")
        page.keyboard.press("Escape")
        dialog.wait_for(state="hidden", timeout=10000)

        # 5. Toggle Dossier view in People
        page.get_by_role("button", name="Dossier", exact=True).click()
        page.get_by_text("Automated Screening:").first.wait_for(timeout=10000)
        _assert_a11y(page, "people-dossier")

        # 6. Sidebar Navigation: Dashboard & Saved Founders -> back to People
        print("[E2E] Step 6: Sidebar Dashboard + Saved", flush=True)
        page.locator('button[aria-label="Dashboard"]').click()
        page.wait_for_url("**/#/dashboard", timeout=10000)
        page.get_by_role("heading", name="Dashboard").wait_for(timeout=10000)
        page.get_by_text("Browse all 70 matches").wait_for(timeout=10000)
        _assert_a11y(page, "dashboard")

        page.locator('button[aria-label="Saved Founders"]').click()
        page.wait_for_url("**/#/saved", timeout=10000)

        page.locator('button[aria-label="People (Table & Dossier)"]').click()
        page.wait_for_url("**/#/people", timeout=10000)

        # 7. Quick Start Top 5 template drafts -> Messages -> Test Send -> Outbox -> Tracker
        page.get_by_role("button", name="Start Template Drafts", exact=True).click()
        page.wait_for_url("**/#/messages", timeout=20000)
        page.get_by_text("Token & Metric Check Passed").first.wait_for(timeout=10000)
        page.get_by_text("Deterministic Template (grounded-nlg)").first.wait_for(timeout=10000)
        _assert_a11y(page, "messages")

        page.get_by_role("button", name="Test Send", exact=True).click()
        page.get_by_role("button", name="Confirm Test Log", exact=True).click()
        page.locator("button", has_text="Outbox (").click()
        page.get_by_role("button", name="Open in Tracker").first.click()
        page.wait_for_url("**/#/tracker", timeout=15000)
        _assert_a11y(page, "tracker-board")

        # Toggle Board & Table in Tracker
        page.get_by_role("button", name="Table", exact=True).click()
        page.locator("table").wait_for(timeout=10000)
        _assert_a11y(page, "tracker-table")
        page.get_by_role("button", name="Board", exact=True).click()

        # 8. Sidebar -> Email Lab + Browser Back / Forward check
        print("[E2E] Step 8: Back/Forward + Email Lab", flush=True)
        page.locator('button[aria-label="Email Finder Lab"]').click()
        page.wait_for_url("**/#/email-lab", timeout=10000)
        page.go_back()
        page.wait_for_url("**/#/tracker", timeout=10000)
        page.go_forward()
        page.wait_for_url("**/#/email-lab", timeout=10000)
        _assert_a11y(page, "email-lab")
        page.get_by_text("Discovery & Verification Coverage").wait_for(timeout=10000)
        page.get_by_text("Direct Summary: Cost per 1,000 Founders").wait_for(timeout=10000)

        # 9. Mandatory Email Discovery assertions: deterministic public_disclosed + pattern_guess + live unmocked call
        mock_mode = {"kind": "public_disclosed"}

        def _mock_verify(route: Route) -> None:
            if mock_mode["kind"] == "public_disclosed":
                payload = {
                    "domain": "composio.dev",
                    "founder_name": "Karan Vaidya",
                    "candidates": [
                        {
                            "pattern": "{first}.{l}@{domain}",
                            "masked_example": "k***.v@composio.dev",
                            "confidence": "Live OSS (npm live registry)",
                            "rationale": "Exact match in composio-core maintainers.",
                        }
                    ],
                    "dns_checked": True,
                    "recipient_accepted": False,
                    "mx_valid": True,
                    "mx_hosts": ["aspmx.l.google.com"],
                    "inferred_provider": "Google Workspace",
                    "has_spf": True,
                    "has_dmarc": True,
                    "catch_all_risk": "High",
                    "catch_all_status": "probe_blocked",
                    "smtp_probe_note": "SMTP probe disabled.",
                    "discovery_status": "public_evidence",
                    "actionable_email": "karan.v@composio.dev",
                    "actionable_kind": "public_disclosed",
                    "actionable_status": "Publicly disclosed in npm live registry; inbox not verified",
                    "actionable_source_url": "https://registry.npmjs.org/composio-core",
                    "live_discoveries": [
                        {
                            "source_kind": "npm live registry",
                            "source_url": "https://registry.npmjs.org/composio-core",
                            "why_belongs": "Live npm maintainer metadata matches founder Karan Vaidya on @composio.dev.",
                            "masked_email": "k***.v@composio.dev",
                            "disclosed_email": "karan.v@composio.dev",
                            "candidate_pattern": "{first}.{l}@{domain}",
                            "evidence_tier": "Public Disclosed Contact",
                            "deliverability_label": "Publicly disclosed; inbox not verified",
                            "fetched_at": "2026-12-06 00:00 UTC",
                        }
                    ],
                    "oss_research_note": "",
                    "discovery_sources": [],
                    "public_contacts": [],
                    "verification_scope": "Mocked deterministic E2E public_disclosed check.",
                    "verification_note": "Live DNS + npm public contact verified.",
                    "cost_tiers": [],
                }
            elif mock_mode["kind"] == "public_disclosed_personal":
                payload = {
                    "domain": "hoppscotch.io",
                    "founder_name": "Liyas Thomas",
                    "candidates": [
                        {
                            "pattern": "{first}@{domain}",
                            "masked_example": "l***@hoppscotch.io",
                            "confidence": "Saved Benchmark Convention",
                            "rationale": "Fallback corporate pattern guess; founder uses public personal email on GitHub.",
                        }
                    ],
                    "dns_checked": True,
                    "recipient_accepted": False,
                    "mx_valid": True,
                    "mx_hosts": ["aspmx.l.google.com"],
                    "inferred_provider": "Google Workspace",
                    "has_spf": True,
                    "has_dmarc": True,
                    "catch_all_risk": "High",
                    "catch_all_status": "probe_blocked",
                    "smtp_probe_note": "SMTP probe disabled.",
                    "discovery_status": "public_evidence",
                    "actionable_email": "liyascthomas@gmail.com",
                    "actionable_kind": "public_disclosed_personal",
                    "actionable_status": "Publicly disclosed personal contact in GitHub live commit; inbox not verified",
                    "actionable_source_url": "https://github.com/hoppscotch/hoppscotch/commit/5d1be0b8f621a38b5566193c70f0776e83dd2e3a",
                    "live_discoveries": [
                        {
                            "source_kind": "GitHub live commit",
                            "source_url": "https://github.com/hoppscotch/hoppscotch/commit/5d1be0b8f621a38b5566193c70f0776e83dd2e3a",
                            "why_belongs": "Live GitHub live commit author identity matches founder Liyas Thomas directly (personal inbox outside @hoppscotch.io).",
                            "masked_email": "l***@gmail.com",
                            "disclosed_email": "liyascthomas@gmail.com",
                            "candidate_pattern": "Public personal address (outside company domain)",
                            "evidence_tier": "Public Disclosed Personal Contact",
                            "deliverability_label": "Publicly disclosed personal contact; inbox not verified",
                            "fetched_at": "2026-12-06 00:00 UTC",
                        }
                    ],
                    "oss_research_note": "",
                    "discovery_sources": [],
                    "public_contacts": [],
                    "verification_scope": "Mocked deterministic E2E public_disclosed_personal check.",
                    "verification_note": "Public personal GitHub commit email found; corporate inbox unverified.",
                    "cost_tiers": [],
                }
            elif mock_mode["kind"] == "pattern_guess":
                payload = {
                    "domain": "raga.ai",
                    "founder_name": "Gaurav Agarwal",
                    "candidates": [
                        {
                            "pattern": "{first}.{last}@{domain}",
                            "masked_example": "g***.a***@raga.ai",
                            "confidence": "Live Team OSS Inferred (PyPI live JSON)",
                            "rationale": "Team maintainer uses first.last@raga.ai; founder address not disclosed.",
                        }
                    ],
                    "dns_checked": True,
                    "recipient_accepted": False,
                    "mx_valid": True,
                    "mx_hosts": ["aspmx.l.google.com"],
                    "inferred_provider": "Google Workspace",
                    "has_spf": True,
                    "has_dmarc": True,
                    "catch_all_risk": "High",
                    "catch_all_status": "probe_blocked",
                    "smtp_probe_note": "SMTP probe disabled.",
                    "discovery_status": "inferred_from_team_oss",
                    "actionable_email": "gaurav.agarwal@raga.ai",
                    "actionable_kind": "pattern_guess",
                    "actionable_status": "Pattern-based guess constructed from 1 public PyPI live JSON team address (kiran.scaria@raga.ai); founder address itself was NOT disclosed and pattern is unverified.",
                    "actionable_source_url": "https://pypi.org/pypi/ragaai-catalyst/json",
                    "live_discoveries": [
                        {
                            "source_kind": "PyPI live JSON",
                            "source_url": "https://pypi.org/pypi/ragaai-catalyst/json",
                            "why_belongs": "Team maintainer on @raga.ai suggests {first}.{last}@{domain}.",
                            "masked_email": "k***.s***@raga.ai",
                            "disclosed_email": "kiran.scaria@raga.ai",
                            "candidate_pattern": "{first}.{last}@{domain}",
                            "evidence_tier": "Inferred Format from Team OSS",
                            "deliverability_label": "Team contact only; founder address not disclosed",
                            "fetched_at": "2026-12-06 00:00 UTC",
                        }
                    ],
                    "oss_research_note": "",
                    "discovery_sources": [],
                    "public_contacts": [],
                    "verification_scope": "Mocked deterministic E2E pattern_guess check.",
                    "verification_note": "Team OSS contact found; founder inbox unverified.",
                    "cost_tiers": [],
                }
            else:
                payload = {
                    "domain": "truefoundry.com",
                    "founder_name": "Abhishek Choudhary",
                    "candidates": [
                        {
                            "pattern": "{first}@{domain}",
                            "masked_example": "a***k@truefoundry.com",
                            "confidence": "Live OSS (PyPI live JSON)",
                            "rationale": "Exact match in PyPI package truefoundry author_email.",
                        }
                    ],
                    "dns_checked": True,
                    "recipient_accepted": False,
                    "mx_valid": True,
                    "mx_hosts": ["aspmx.l.google.com"],
                    "inferred_provider": "Google Workspace",
                    "has_spf": True,
                    "has_dmarc": True,
                    "catch_all_risk": "Low / Non-catch-all",
                    "catch_all_status": "probe_blocked",
                    "smtp_probe_note": "SMTP probe disabled.",
                    "discovery_status": "public_evidence",
                    "actionable_email": "abhishek@truefoundry.com",
                    "actionable_kind": "public_disclosed",
                    "actionable_status": "Publicly disclosed in PyPI live JSON; inbox not verified",
                    "actionable_source_url": "https://pypi.org/pypi/truefoundry/json",
                    "live_discoveries": [
                        {
                            "source_kind": "PyPI live JSON",
                            "source_url": "https://pypi.org/pypi/truefoundry/json",
                            "why_belongs": "Live PyPI metadata author 'Abhishek Choudhary' matches founder directly.",
                            "masked_email": "a***k@truefoundry.com",
                            "disclosed_email": "abhishek@truefoundry.com",
                            "candidate_pattern": "{first}@{domain}",
                            "evidence_tier": "Public Disclosed Contact",
                            "deliverability_label": "Publicly disclosed; inbox not verified",
                            "fetched_at": "2026-12-07 00:00 UTC",
                        }
                    ],
                    "oss_research_note": "",
                    "discovery_sources": [],
                    "public_contacts": [],
                    "verification_scope": "Mocked deterministic E2E public_disclosed PyPI check.",
                    "verification_note": "Live DNS + PyPI public contact checked.",
                    "cost_tiers": [],
                }
            route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))

        page.route("**/api/email/verify-pattern", _mock_verify)

        # Case A: Mandatory Publicly Disclosed Contact assertion
        page.get_by_role("button", name="composio.dev", exact=True).click()
        page.get_by_role("button", name="Analyze Domain", exact=True).click()
        page.get_by_text("Domain Mail Infrastructure (composio.dev)").wait_for(timeout=10000)
        card = page.get_by_test_id("actionable-public-contact")
        card.wait_for(timeout=10000)
        card_txt = card.text_content() or ""
        assert "Publicly Disclosed Contact Address" in card_txt, card_txt
        assert "karan.v@composio.dev" in card_txt, card_txt
        assert "Publicly disclosed; inbox not verified" in card_txt, card_txt

        # Case B: Mandatory Team Pattern-Guess assertion (must NOT say "Publicly disclosed")
        mock_mode["kind"] = "pattern_guess"
        page.get_by_role("button", name="raga.ai", exact=True).click()
        page.get_by_role("button", name="Analyze Domain", exact=True).click()
        page.get_by_text("Domain Mail Infrastructure (raga.ai)").wait_for(timeout=10000)
        card.wait_for(timeout=10000)
        guess_txt = card.text_content() or ""
        assert "Suggested Email Guess (From 1 Team Address)" in guess_txt, guess_txt
        assert "gaurav.agarwal@raga.ai" in guess_txt, guess_txt
        assert "Pattern-based guess; founder address not disclosed" in guess_txt, guess_txt
        assert "Publicly disclosed" not in guess_txt, f"Pattern guess mislabeled as public: {guess_txt}"

        # Case C: Deterministic Publicly Disclosed Personal Contact check (hoppscotch.io -> gmail)
        mock_mode["kind"] = "public_disclosed_personal"
        page.get_by_label("Startup Domain").fill("hoppscotch.io")
        page.get_by_label("Founder Full Name").fill("Liyas Thomas")
        page.get_by_role("button", name="Analyze Domain", exact=True).click()
        page.get_by_text("Domain Mail Infrastructure (hoppscotch.io)").wait_for(timeout=10000)
        card.wait_for(timeout=10000)
        pers_txt = card.text_content() or ""
        assert "Publicly Disclosed Personal Contact" in pers_txt, pers_txt
        assert "liyascthomas@gmail.com" in pers_txt, pers_txt
        assert "Public personal contact; inbox not verified" in pers_txt, pers_txt

        # Case D: Deterministic PyPI OSS check in default CI; unmocked live PyPI check under --live-oss-check
        if args.live_oss_check:
            page.unroute("**/api/email/verify-pattern")
        else:
            mock_mode["kind"] = "public_disclosed_pypi"
        page.get_by_role("button", name="truefoundry.com", exact=True).click()
        page.get_by_role("button", name="Analyze Domain", exact=True).click()
        page.get_by_text("Domain Mail Infrastructure (truefoundry.com)").wait_for(timeout=30000)
        page.get_by_text("Ranked Pattern Permutations").wait_for(timeout=10000)
        card.wait_for(timeout=10000)
        live_txt = card.text_content() or ""
        assert "Publicly Disclosed Contact Address" in live_txt, live_txt
        assert "abhishek@truefoundry.com" in live_txt, live_txt
        assert "Publicly disclosed; inbox not verified" in live_txt, live_txt
        page.get_by_text("Live OSS Endpoint Discovery").wait_for(timeout=10000)
        page.get_by_text("PyPI live JSON").first.wait_for(timeout=10000)
        _assert_a11y(page, "email-lab-results")

        # Keep Email Lab mobile checks deterministic unless --live-oss-check is explicitly requested
        if args.live_oss_check:
            page.unroute("**/api/email/verify-pattern")
        # 10. Mobile overflow verification at 390x844 and 320x568 across all views + drawer
        print("[E2E] Step 10: Mobile 390/320 sweep", flush=True)
        routes_to_check = [
            ("onboarding", f"{base_url}/#/onboarding"),
            ("dashboard", f"{base_url}/#/dashboard"),
            ("people", f"{base_url}/#/people"),
            ("email-lab", f"{base_url}/#/email-lab"),
            ("messages", f"{base_url}/#/messages"),
            ("tracker", f"{base_url}/#/tracker"),
        ]
        for vp in ({"width": 390, "height": 844}, {"width": 320, "height": 568}):
            vp_label = f"{vp['width']}x{vp['height']}"
            page.set_viewport_size(vp)
            for label, route_url in routes_to_check:
                page.goto(route_url, wait_until="networkidle")
                page.wait_for_timeout(150)
                _assert_no_overflow(page, vp_label, label)
            page.goto(f"{base_url}/#/email-lab", wait_until="networkidle")
            if not args.live_oss_check:
                mock_mode["kind"] = "public_disclosed_personal"
            page.get_by_label("Founder Full Name").fill("Liyas Thomas")
            page.get_by_label("Startup Domain").fill("hoppscotch.io")
            page.get_by_role("button", name="Analyze Domain", exact=True).click()
            page.get_by_test_id("actionable-public-contact").wait_for(timeout=30000)
            _assert_no_overflow(page, vp_label, "email-lab-hoppscotch")
            if not args.live_oss_check:
                mock_mode["kind"] = "public_disclosed_pypi"
            page.get_by_role("button", name="truefoundry.com", exact=True).click()
            page.get_by_role("button", name="Analyze Domain", exact=True).click()
            page.get_by_text("Domain Mail Infrastructure (truefoundry.com)").wait_for(timeout=30000)
            page.get_by_test_id("actionable-public-contact").wait_for(timeout=30000)
            _assert_no_overflow(page, vp_label, "email-lab-live")
            page.goto(f"{base_url}/#/people", wait_until="networkidle")
            page.locator('button[aria-label^="Inspect "]').first.click()
            page.locator('[role="dialog"]').wait_for(timeout=10000)
            _assert_no_overflow(page, vp_label, "people-drawer")
            page.keyboard.press("Escape")

        # 11. Delete My Data clears session cleanly
        page.set_viewport_size({"width": 1440, "height": 900})
        page.locator('button[aria-label="Edit Background & CV"]').click()
        page.wait_for_url("**/#/onboarding", timeout=10000)
        page.get_by_role("button", name="Delete My Data", exact=True).click()
        page.get_by_text("All profiles, drafts, saved flags, and outreach records in this session have been deleted.").wait_for(
            timeout=15000
        )

        browser.close()

    if console_errors or page_errors or http_errors:
        raise AssertionError(
            f"Browser errors detected: console={console_errors}, page={page_errors}, http={http_errors}"
        )
    print(
        f"Playwright E2E + automated WCAG 2.0/2.1 Level A/AA (axe-core), keyboard & aria-live + Responsive (1440x900, 390x844, 320x568) PASSED (commit={expected_commit})"
    )


if __name__ == "__main__":
    main()
