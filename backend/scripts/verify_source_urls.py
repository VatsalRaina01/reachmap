"""Automated HTML keyword screening aid for curated startup records in data/indian_startups.json.

IMPORTANT BOUNDARY: Keyword co-occurrence in fetched public HTML is an *automated screening aid*,
not proof of factual verification. False-positive safeguards enforced here:
- Uses strict alphanumeric word boundaries (`(?<![a-z0-9])...(?![a-z0-9])`), never loose substrings.
- `founder`: requires founder name + leadership role term (`founder`, `ceo`, etc.) within 250 chars.
- `stage_and_location`: requires BOTH city and exact stage (for `Growth`, explicit late-stage
  phrases only — never generic words like "funding", "series", or "founded").
- `product_and_stack`: requires word-bounded brand match + >= 2 word-bounded stack/product terms.
- `recent_hook`: requires >= 3 claim keywords co-occurring within one 280-char passage window.
- Stores exact verbatim `evidence_excerpt` snippets + URLs in `data/source_content_audit.json`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from html.parser import HTMLParser
import html as html_lib
import json
from pathlib import Path
import re
from urllib.parse import urlparse

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
STARTUPS_PATH = ROOT_DIR / "data" / "indian_startups.json"
AUDIT_PATH = ROOT_DIR / "data" / "source_content_audit.json"

TRUSTED_EXTERNAL_HOSTS = {
    "en.wikipedia.org",
    "github.com",
    "ycombinator.com",
    "elevationcapital.com",
    "peakxv.com",
    "stellarisvp.com",
    "piventures.in",
    "lsip.com",
    "kalaari.com",
    "fossunited.org",
    "wellfound.com",
    "entrackr.com",
    "thesaasnews.com",
    "indianstartuptimes.com",
    "digitalhealthnews.com",
    "startupmap.in",
    "promptql.io",
    "theventurecodex.com",
    "vamsikurama.com",
    "newsroom.darwinbox.com",
    "clear.in",
}

KNOWN_EXTRA_SOURCES: dict[str, list[str]] = {
    "sarvam-ai": [
        "https://en.wikipedia.org/wiki/Sarvam_AI",
        "https://www.peakxv.com/companies/sarvam-ai",
    ],
    "composio": [
        "https://github.com/ComposioHQ/composio",
        "https://docs.composio.dev",
        "https://www.elevationcapital.com/portfolio/composio",
    ],
    "truefoundry": ["https://en.wikipedia.org/wiki/TrueFoundry"],
    "portkey": ["https://github.com/Portkey-AI/gateway"],
    "maxim-ai": [
        "https://www.elevationcapital.com/portfolio/maxim",
        "https://github.com/maximhq/bifrost",
        "https://www.getmaxim.ai/blog/beyond-the-sdk-why-ai-teams-love-http-endpoint-based-evals/",
    ],
    "raga-ai": [
        "https://github.com/raga-ai-hub/RagaAI-Catalyst",
        "https://www.piventures.in/portfolio/raga-ai",
    ],
    "signoz": ["https://github.com/SigNoz/signoz", "https://www.ycombinator.com/companies/signoz"],
    "appsmith": ["https://github.com/appsmithorg/appsmith"],
    "smallest-ai": ["https://github.com/smallest-inc"],
    "limechat": ["https://www.stellarisvp.com/portfolio/limechat/"],
    "sprinto": [
        "https://www.elevationcapital.com/investment/sprinto/",
        "https://trust.sprinto.com/",
    ],
    "gushwork": [
        "https://lsip.com/company/gushwork/",
        "https://www.gushwork.ai/blog",
    ],
    "scapia": [
        "https://www.peakxv.com/companies/scapia",
        "https://www.elevationcapital.com/investment/scapia",
    ],
    "devrev": [
        "https://github.com/devrev",
        "https://developer.devrev.ai/",
        "https://en.wikipedia.org/wiki/Dheeraj_Pandey",
    ],
    "hasura": ["https://github.com/hasura/graphql-engine"],
    "observe-ai": ["https://www.ycombinator.com/companies/observe-ai"],
    "hoppscotch": ["https://github.com/hoppscotch/hoppscotch"],
    "emergent": ["https://www.ycombinator.com/companies/emergent"],
    "nurix-ai": [
        "https://www.nuplay.ai/recognitions/gartner-names-nuplay-ai-in-its-2026-emerging-tech-impact-radar-india",
        "https://en.wikipedia.org/wiki/Mukesh_Bansal",
    ],
    "ultrahuman": ["https://en.wikipedia.org/wiki/Ultrahuman"],
    "pixxel": ["https://en.wikipedia.org/wiki/Pixxel"],
    "postman": ["https://en.wikipedia.org/wiki/Postman_(software)"],
    "browserstack": ["https://en.wikipedia.org/wiki/BrowserStack"],
    "razorpay": [
        "https://en.wikipedia.org/wiki/Razorpay",
        "https://www.peakxv.com/companies/razorpay",
        "https://www.ycombinator.com/companies/razorpay",
    ],
    "atlan": ["https://www.ycombinator.com/companies/atlan"],
    "qure-ai": ["https://en.wikipedia.org/wiki/Qure.ai"],
}

STOPWORDS = {
    "about", "across", "after", "alongside", "and", "automated", "based", "build", "building",
    "built", "early", "enterprise", "first", "focus", "from", "growing", "helps", "helping",
    "india", "indian", "into", "launched", "leading", "modern", "multi", "next", "open",
    "platform", "platforms", "production", "real", "scaling", "startup", "teams", "their",
    "tools", "using", "with", "work", "workflow", "workflows",
}


class _VisibleTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data.strip():
            self.chunks.append(data.strip())


def _extract_visible_text(raw_html: str) -> str:
    parser = _VisibleTextExtractor()
    try:
        parser.feed(raw_html[:350000])
        text = " ".join(parser.chunks)
    except Exception:
        text = re.sub(r"<[^>]+>", " ", raw_html[:350000])
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _norm_host(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def _word_search(term: str, text_low: str) -> re.Match[str] | None:
    return re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text_low)


def _snippet_around(text_orig: str, start: int, end: int, pad: int = 90) -> str:
    lo = max(0, start - pad)
    hi = min(len(text_orig), end + pad)
    snip = text_orig[lo:hi].strip()
    if lo > 0:
        snip = "..." + snip
    if hi < len(text_orig):
        snip = snip + "..."
    return snip


def _keywords_from_phrase(phrase: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9][a-z0-9.+-]{2,}", phrase.lower())
    return [t for t in tokens if len(t) >= 4 and t not in STOPWORDS]


def _best_window_match(
    pages: list[tuple[str, str]],
    terms: list[str],
    window: int = 280,
) -> tuple[list[str], str, str]:
    """Return (matched_terms_in_window, excerpt, matched_url) for densest contiguous passage."""
    best_hits: list[str] = []
    best_excerpt = ""
    best_url = ""

    for url, text_orig in pages:
        text_low = text_orig.lower()
        positions: list[tuple[int, int, str]] = []
        for term in terms:
            for m in re.finditer(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text_low):
                positions.append((m.start(), m.end(), term))
        positions.sort()
        if not positions:
            continue

        for i, (s_pos, _, _) in enumerate(positions):
            win_terms: list[str] = []
            end_pos = s_pos
            for p_start, p_end, term in positions[i:]:
                if p_start - s_pos > window:
                    break
                if term not in win_terms:
                    win_terms.append(term)
                end_pos = max(end_pos, p_end)
            if len(win_terms) > len(best_hits):
                best_hits = win_terms
                best_excerpt = _snippet_around(text_orig, s_pos, end_pos, pad=45)
                best_url = url

    return best_hits, best_excerpt, best_url


def _check_field_against_pages(
    field: str,
    s: dict,
    pages: list[tuple[str, str]],
) -> tuple[str, list[str], list[str], str, str, dict | None]:
    """Return (status, matched_tokens, missing_components, evidence_excerpt, evidence_url, components)."""
    if not pages:
        return "url_unreachable", [], ["http_2xx_page"], "", "", None

    if field == "founder":
        full_name = s["founder"]["name"].strip()
        company_tok = re.split(r"\s*\(", s["company"])[0].strip().lower()
        brand_parts = [p for p in re.findall(r"[a-z0-9]{3,}", company_tok)]
        if s["id"] == "nurix-ai":
            brand_parts.append("nurix")
        role_terms = ["founder", "co-founder", "cofounder", "ceo", "chief executive", "cto", "founded", "started"]
        # 1. Preferred: exact full founder name + leadership role token within 250 chars;
        #    on general Wikipedia/biography pages, require current startup brand within ±600 chars
        #    so prior-company sections (e.g. Nutanix/Meraki Labs) are not misattributed.
        best_pair: tuple[int, str, str, str] | None = None
        for url, text_orig in pages:
            text_low = text_orig.lower()
            is_wiki = "wikipedia.org" in url.lower()
            for m in re.finditer(rf"(?<![a-z]){re.escape(full_name.lower())}(?![a-z])", text_low):
                lo = max(0, m.start() - 250)
                hi = min(len(text_low), m.end() + 250)
                window_low = text_low[lo:hi]
                if is_wiki and not any(_word_search(bp, text_low[max(0, m.start()-400):min(len(text_low), m.end()+400)]) for bp in brand_parts):
                    continue
                for r in role_terms:
                    rm = _word_search(r, window_low)
                    if not rm:
                        continue
                    r_start = lo + rm.start()
                    r_end = lo + rm.end()
                    gap = max(0, max(r_start - m.end(), m.start() - r_end))
                    if gap <= 250:
                        span_s = min(m.start(), r_start)
                        span_e = max(m.end(), r_end)
                        excerpt = _snippet_around(text_orig, span_s, span_e, pad=45)
                        if not best_pair or gap < best_pair[0]:
                            best_pair = (gap, r, excerpt, url)
        if best_pair:
            _, role_tok, excerpt, url = best_pair
            return "html_tokens_screened", [full_name, role_tok], [], excerpt, url, None

        # 2. Fallback partial: exact full name appears without adjacent role term (or without brand context)
        for url, text_orig in pages:
            text_low = text_orig.lower()
            m = _word_search(full_name, text_low)
            if m:
                excerpt = _snippet_around(text_orig, m.start(), m.end(), pad=70)
                return "http_ok_partial_match", [full_name], ["founder_role_near_name"], excerpt, url, None
        return "http_ok_token_not_found", [], ["founder_full_name", "founder_role_near_name"], "", "", None

    if field == "stage_and_location":
        city = s.get("hq_city", "").lower()
        city_aliases = [city] if city else []
        if city == "bengaluru":
            city_aliases.append("bangalore")
        elif city == "gurugram":
            city_aliases.append("gurgaon")
        stage = s.get("stage", "").lower()
        if stage == "growth":
            stage_aliases = ["growth stage", "stage growth", "series d", "series e", "series f", "series g", "late stage", "unicorn"]
        elif stage == "acquired":
            stage_aliases = ["acquired", "acquisition"]
        else:
            stage_aliases = [stage] if stage else []

        investor_footer_re = re.compile(
            r"(new delhi,\s*bengaluru|bengaluru,\s*new delhi|all rights reserved|elevation capital|"
            r"stellaris venture partners|peak xv partners|office locations|reach us at|privacy policy|"
            r"rmz ecoworld|indiqube|dos colony|subscribe to our newsletter|latest media|"
            r"web design agency|seed-stage guide|campus 31)",
            re.IGNORECASE,
        )

        city_hit: tuple[str, str, str] | None = None
        stage_hit: tuple[str, str, str] | None = None
        for url, text_orig in pages:
            text_low = text_orig.lower()
            is_vc = _norm_host(url) in TRUSTED_EXTERNAL_HOSTS and _norm_host(url) != "en.wikipedia.org"
            if not city_hit:
                for ca in city_aliases:
                    for m in re.finditer(rf"(?<![a-z0-9]){re.escape(ca)}(?![a-z0-9])", text_low):
                        ctx = _snippet_around(text_orig, m.start(), m.end(), 75)
                        if is_vc and investor_footer_re.search(ctx):
                            continue
                        city_hit = (ca, ctx, url)
                        break
                    if city_hit:
                        break
            if not stage_hit:
                for sa in stage_aliases:
                    for m in re.finditer(rf"(?<![a-z0-9]){re.escape(sa)}(?![a-z0-9])", text_low):
                        ctx = _snippet_around(text_orig, m.start(), m.end(), 65)
                        if is_vc and investor_footer_re.search(ctx):
                            continue
                        stage_hit = (sa, ctx, url)
                        break
                    if stage_hit:
                        break

        components = {
            "city": {
                "matched": bool(city_hit),
                "token": city_hit[0] if city_hit else "",
                "url": city_hit[2] if city_hit else "",
                "excerpt": city_hit[1] if city_hit else "",
            },
            "stage": {
                "matched": bool(stage_hit),
                "token": stage_hit[0] if stage_hit else "",
                "url": stage_hit[2] if stage_hit else "",
                "excerpt": stage_hit[1] if stage_hit else "",
            },
        }
        matched = [x[0] for x in (city_hit, stage_hit) if x]
        missing: list[str] = []
        if not city_hit:
            missing.append(f"city:{s.get('hq_city', '')}")
        if not stage_hit:
            missing.append(f"stage:{s.get('stage', '')}")
        if city_hit and stage_hit:
            excerpt = f"[city @ {_norm_host(city_hit[2])}] {city_hit[1]} | [stage @ {_norm_host(stage_hit[2])}] {stage_hit[1]}"
            ev_url = city_hit[2] if city_hit[2] == stage_hit[2] else f"{city_hit[2]} | {stage_hit[2]}"
            return "html_tokens_screened", matched, [], excerpt, ev_url, components
        if matched:
            first = city_hit or stage_hit
            assert first is not None
            return "http_ok_partial_match", matched, missing, first[1], first[2], components
        return "http_ok_token_not_found", [], missing, "", "", components

    if field == "product_and_stack":
        company_tok = re.split(r"\s*\(", s["company"])[0].strip().lower()
        brand_parts = [p for p in re.findall(r"[a-z0-9]{3,}", company_tok)]
        stack_terms = [t.lower() for t in (s.get("tech_stack") or []) + (s.get("domain_tags") or [])]
        one_liner_kws = _keywords_from_phrase(s.get("one_liner", ""))
        pool = list(dict.fromkeys([t for t in stack_terms + one_liner_kws if len(t) >= 2]))

        # Score ONLY tokens that literally co-occur inside the saved excerpt window alongside brand_term
        best_match: tuple[int, list[str], str, str] | None = None
        for url, text_orig in pages:
            text_low = text_orig.lower()
            brand_m = next((_word_search(bp, text_low) for bp in brand_parts if _word_search(bp, text_low)), None)
            if not brand_m:
                continue
            hits, win_snip, _ = _best_window_match([(url, text_orig)], pool, window=380)
            if hits:
                # Guarantee every token in matched_tokens appears inside win_snip
                snip_low = win_snip.lower()
                in_snip = [t for t in hits if _word_search(t, snip_low)]
                if not best_match or len(in_snip) > best_match[0]:
                    best_match = (len(in_snip), in_snip[:5], win_snip, url)
            else:
                snip = _snippet_around(text_orig, brand_m.start(), brand_m.end(), 80)
                if not best_match:
                    best_match = (0, [], snip, url)

        if best_match and best_match[0] >= 2:
            return "html_tokens_screened", best_match[1], [], best_match[2], best_match[3], None
        if best_match and best_match[0] == 1:
            return "http_ok_partial_match", best_match[1], ["second_product_or_stack_token_in_passage"], best_match[2], best_match[3], None
        return "http_ok_token_not_found", [], ["brand_plus_two_word_bounded_tokens_in_passage"], "", "", None

    if field == "recent_hook":
        hook_kws = _keywords_from_phrase(s.get("recent_hook", ""))
        proper_nouns = [
            t.lower()
            for t in re.findall(r"\b[A-Z][A-Za-z0-9.-]{2,}\b", s.get("recent_hook", ""))
            if t.lower() not in STOPWORDS
        ]
        candidates = list(dict.fromkeys(proper_nouns + hook_kws))
        needed = min(3, max(1, len(candidates)))
        hits, win_excerpt, win_url = _best_window_match(pages, candidates, window=280)
        snip_low = win_excerpt.lower()
        in_snip = [t for t in hits if _word_search(t, snip_low)]
        if len(in_snip) >= needed:
            return "html_tokens_screened", in_snip[:5], [], win_excerpt, win_url, None
        if in_snip:
            return "http_ok_partial_match", in_snip[:2], [f"need_{needed}_hook_tokens_in_280ch_window"], win_excerpt, win_url, None
        return "http_ok_token_not_found", [], [f"need_{needed}_hook_tokens_in_280ch_window"], "", "", None

    return "http_ok_token_not_found", [], ["unknown_field"], "", "", None


def main() -> None:
    startups = json.loads(STARTUPS_PATH.read_text(encoding="utf-8"))
    headers = {"User-Agent": "ReachMapSourceCheck/1.0 (read-only URL verification)"}
    today_iso = datetime.now(timezone.utc).date().isoformat()
    audit_records: list[dict] = []

    with httpx.Client(follow_redirects=True, timeout=6.0, headers=headers) as client:
        page_cache: dict[str, tuple[int | str, str, str]] = {}

        def _fetch(url: str, expected_host: str) -> tuple[bool, int | str, str, str]:
            if url not in page_cache:
                try:
                    resp = client.get(url)
                    if not (200 <= resp.status_code < 400):
                        page_cache[url] = (resp.status_code, str(resp.url), "")
                    else:
                        vis_text = _extract_visible_text(resp.text)
                        for tail_marker in ("Related Startup Deep Dives", "Similar startups"):
                            if tail_marker in vis_text:
                                vis_text = vis_text.split(tail_marker, 1)[0]
                        page_cache[url] = (resp.status_code, str(resp.url), vis_text)
                except Exception as exc:
                    page_cache[url] = (type(exc).__name__, url, "")

            status, final_url, vis_text = page_cache[url]
            if not isinstance(status, int) or not (200 <= status < 400):
                return False, status, final_url, ""
            start_host = _norm_host(url)
            end_host = _norm_host(final_url)
            if end_host != start_host and start_host == expected_host and end_host not in TRUSTED_EXTERNAL_HOSTS:
                return False, f"Redirect {start_host}->{end_host}", final_url, ""
            return True, status, final_url, vis_text

        for s in startups:
            sid = s["id"]
            expected_host = _norm_host(s["website"])
            candidates = list(s.get("source_urls", []))
            field_sources = s.get("field_sources") or {}
            for urls in field_sources.values():
                for u in urls:
                    if u not in candidates:
                        candidates.append(u)
            for u in [s["website"], *KNOWN_EXTRA_SOURCES.get(sid, [])]:
                if u not in candidates:
                    candidates.append(u)

            verified_urls: list[str] = []
            warnings: list[str] = []
            seen: set[str] = set()
            for url in candidates:
                if url in seen:
                    continue
                seen.add(url)
                ok, status, _, _ = _fetch(url, expected_host)
                if ok:
                    verified_urls.append(url)
                else:
                    warnings.append(f"{status} ({url})")
                if len(verified_urls) >= 10:
                    break

            s["source_urls"] = verified_urls
            s["last_checked"] = today_iso

            field_checks: dict[str, str] = {}
            field_evidence_detail: dict[str, dict] = {}
            for field, urls in field_sources.items():
                fetched_pages: list[tuple[str, str]] = []
                checked_urls: list[str] = []
                for u in urls:
                    ok, _, _, vis_text = _fetch(u, expected_host)
                    if ok and vis_text:
                        fetched_pages.append((u, vis_text))
                        checked_urls.append(u)
                check_status, matched_tokens, missing_parts, excerpt, ev_url, components = _check_field_against_pages(
                    field, s, fetched_pages
                )
                field_checks[field] = check_status
                detail = {
                    "urls": urls,
                    "http_ok_urls": checked_urls,
                    "status": check_status,
                    "matched_tokens": matched_tokens,
                    "missing_components": missing_parts,
                    "evidence_url": ev_url,
                    "evidence_excerpt": excerpt,
                }
                if components:
                    detail["components"] = components
                field_evidence_detail[field] = detail

            s["field_checks"] = field_checks
            if field_sources:
                matched_count = sum(1 for v in field_checks.values() if v == "html_tokens_screened")
                founder_st = field_checks.get("founder", "")
                if founder_st == "html_tokens_screened":
                    founder_note = "founder+role co-located"
                elif founder_st == "http_ok_partial_match":
                    founder_note = "founder name only (role token missing nearby)"
                elif field_sources.get("founder"):
                    founder_note = "founder link unconfirmed"
                else:
                    founder_note = "founder unmapped"
                s["last_verified"] = (
                    f"Automated HTML screening: {matched_count}/{len(field_sources)} fields ({founder_note}; {today_iso})"
                )
            else:
                s["last_verified"] = f"URL reachability checked {today_iso} (claims unmapped)"

            audit_records.append(
                {
                    "id": sid,
                    "company": s["company"],
                    "founder": s["founder"]["name"],
                    "verified_source_urls": verified_urls,
                    "field_checks": field_checks,
                    "field_evidence": field_evidence_detail,
                    "last_verified": s["last_verified"],
                }
            )
            note_tail = f" | WARN: {'; '.join(warnings)}" if warnings else ""
            print(f"{s['company']:28} -> {s['last_verified']}{note_tail}")

    STARTUPS_PATH.write_text(json.dumps(startups, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    cited_records = [r for r in audit_records if r["field_checks"]]
    founder_matched = sum(1 for r in cited_records if r["field_checks"].get("founder") == "html_tokens_screened")
    full_4of4 = sum(
        1
        for r in cited_records
        if len(r["field_checks"]) == 4 and all(v == "html_tokens_screened" for v in r["field_checks"].values())
    )
    audit_summary = {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "audit_method": "automated_html_keyword_screening_aid",
        "total_startups": len(startups),
        "records_with_field_sources": len(cited_records),
        "founder_html_tokens_screened_count": founder_matched,
        "all_four_fields_html_tokens_screened_count": full_4of4,
        "records_url_only": len(startups) - len(cited_records),
        "human_reviewed_count": 0,
        "human_verification_note": (
            "Zero entries have formal manual verification recorded yet; automated HTML keyword "
            "co-occurrence confirms passage proximity only and does not prove freshness or factual truth."
        ),
        "note": (
            "Automated HTML keyword screening aid ONLY — does NOT constitute full claim verification. "
            "Requires word-bounded co-located name+role (<=250ch) for founder, BOTH city and exact stage "
            "for stage_and_location, word-bounded brand+>=2 stack/product terms, and >=3 hook keywords "
            "within one 280ch passage window. Verbatim excerpts are saved per field for manual review."
        ),
        "records": audit_records,
    }
    AUDIT_PATH.write_text(json.dumps(audit_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"\nUpdated {STARTUPS_PATH} & wrote {AUDIT_PATH}: "
        f"{len(cited_records)} cited, {founder_matched} founder+role co-located, "
        f"{full_4of4} full 4/4 passage-screened."
    )


if __name__ == "__main__":
    main()
