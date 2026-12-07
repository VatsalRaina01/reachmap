"""Founder email pattern discovery, read-only DNS/MX checks, and cited cost-per-1000 estimator.

Note on verification scope:
- Read-only DNS lookups (MX, SPF, DMARC) confirm whether a *domain* is configured
  to receive email and identify its mail host (e.g., Google Workspace, Microsoft 365).
- DNS lookups do NOT verify that an individual mailbox (e.g., founder@domain) exists
  or will accept mail. ReachMap keeps `recipient_accepted = False` unless a non-sending
  canary + RCPT TO probe shows the domain rejects unknown addresses and the server accepted
  the candidate at probe time (inbox delivery still unconfirmed).
"""

from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import getaddresses
from functools import lru_cache
import ipaddress
import json
import os
from pathlib import Path
import re
import smtplib
import socket
import threading
import time
from urllib.parse import quote, urlparse
import dns.resolver
import httpx

from .schemas import CostTier, EmailCandidate, EmailVerifyResult, LiveEmailDiscovery

RESEARCH_SAMPLE_PATH = Path(__file__).resolve().parents[2] / "data" / "founder_email_research.json"


MAILTO_RE = re.compile(
    r"mailto:([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})",
    re.IGNORECASE,
)

COST_TIERS: list[CostTier] = [
    CostTier(
        tier_name="1. Open DNS/MX + Homepage Mailto (Implemented Now)",
        cost_per_1000_usd="$0 (compute-only)",
        billing_basis="Open-source local execution (zero API keys)",
        implemented_in_reachmap=True,
        pipeline_steps=(
            "Generates candidate name patterns, runs read-only DNS MX/SPF/DMARC lookup (dnspython), "
            "and scans homepage HTML for public mailto: aliases."
        ),
        accuracy_note=(
            "Confirms domain mail infrastructure only (e.g., Google Workspace / M365); "
            "does NOT prove private founder mailbox existence or catch-all acceptance."
        ),
        source_url="https://github.com/rthalley/dnspython",
        source_accessed="2026-12-06",
    ),
    CostTier(
        tier_name="2. Proposed Hybrid Waterfall — Reoon (Future Pipeline)",
        cost_per_1000_usd="~$0.42 marginal ($11.90 min pack)",
        billing_basis="Marginal estimate @ illustrative 35% routing, 1 pattern/founder; upfront pack $11.90 / 10k credits",
        implemented_in_reachmap=False,
        pipeline_steps=(
            "NOT run in current prototype. Proposed workflow: drop non-MX domains free via DNS, "
            "then pay Reoon PAYG ($11.90 for 10,000 non-expiring credits = $1.19/1k) for 1 candidate "
            "address per founder on an illustrative 35% uncertain slice (k variants scales spend k×)."
        ),
        accuracy_note=(
            "35% routing fraction is a planning assumption, not measured; catch-all Google Workspace / "
            "M365 domains in curated startup samples still leave pattern guesses probabilistic."
        ),
        source_url="https://emailverifier.reoon.com/",
        source_accessed="2026-12-06",
    ),
    CostTier(
        tier_name="3. Proposed Full Bulk Verify — MillionVerifier (Future)",
        cost_per_1000_usd="$3.90 (10k PAYG pack)",
        billing_basis="Upfront $39 one-time PAYG package (10,000 credits; assumes 1 pattern/founder)",
        implemented_in_reachmap=False,
        pipeline_steps=(
            "NOT run in current prototype. Verifies 1 candidate address per founder via MillionVerifier "
            "smallest PAYG pack ($39 for 10,000 non-expiring credits = $0.0039/check); testing multiple "
            "variants per founder multiplies credits used."
        ),
        accuracy_note=(
            "Lower upfront entry than enterprise tools when verifying 10k leads end-to-end, "
            "though catch-all domains still yield uncertain results."
        ),
        source_url="https://www.millionverifier.com/why-millionverifier/best-email-verification-prices/",
        source_accessed="2026-12-06",
    ),
    CostTier(
        tier_name="4. Proposed Bulk Verify — NeverBounce (Future)",
        cost_per_1000_usd="$5.00 (10k PAYG pack)",
        billing_basis="Upfront $50 PAYG for 10,000 credits (12-month expiry) or $49/mo Growth",
        implemented_in_reachmap=False,
        pipeline_steps=(
            "NOT run in current prototype. Full-list bulk verification via NeverBounce "
            "Pay-As-You-Go ($50 for 10,000 credits = $0.005/verification) or Growth ($49/mo for 10k)."
        ),
        accuracy_note=(
            "Widely used bulk verifier tier; credits expire after 12 months on PAYG."
        ),
        source_url="https://www.neverbounce.com/pricing",
        source_accessed="2026-12-06",
    ),
    CostTier(
        tier_name="5. Proposed B2B Finder + Verifier — Hunter.io (Future)",
        cost_per_1000_usd="$49/mo Starter (2k unified credits)",
        billing_basis="Monthly subscription ($49/mo Starter = 1 credit/search or 0.5 credits/verify)",
        implemented_in_reachmap=False,
        pipeline_steps=(
            "NOT run in current prototype. Commercial domain discovery + verification via Hunter Starter "
            "($49/mo for 2,000 credits: up to 2,000 found emails or up to 4,000 verifications; "
            "Data Platform splits search vs verification 1:1)."
        ),
        accuracy_note=(
            "Provides direct database contact lookup when founder name patterns miss, at higher unit cost."
        ),
        source_url="https://hunter.io/pricing/",
        source_accessed="2026-12-06",
    ),
]


HOSTNAME_RE = re.compile(
    r"^(?=.{3,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)
BLOCKED_HOST_TLDS = {".local", ".localhost", ".internal", ".arpa", ".lan", ".home", ".corp"}


def _clean_domain(domain: str) -> str:
    cleaned = re.sub(r"^https?://", "", domain.strip().lower())
    return cleaned.split("/")[0].split(":")[0].removeprefix("www.")


def validate_public_hostname(domain: str) -> str:
    """Validate strictly that input is a public multi-label DNS hostname (never raw IP or local suffix)."""
    cleaned = _clean_domain(domain)
    if not HOSTNAME_RE.match(cleaned):
        raise ValueError("Please enter a valid public domain name (e.g., getmaxim.ai).")
    try:
        ipaddress.ip_address(cleaned)
        raise ValueError("Raw IP addresses are not permitted.")
    except ValueError as exc:
        if "not permitted" in str(exc):
            raise
    if any(cleaned.endswith(tld) or cleaned == tld.lstrip(".") for tld in BLOCKED_HOST_TLDS):
        raise ValueError("Internal/local hostnames are not permitted.")
    return cleaned


def _is_public_routable_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _assert_public_routable_host(hostname: str) -> set[str]:
    """Resolve hostname once and reject any private, loopback, link-local, or reserved IP."""
    resolved: set[str] = set()
    try:
        infos = socket.getaddrinfo(hostname, None)
    except OSError:
        return resolved
    for info in infos:
        addr = info[4][0].split("%")[0]
        if not _is_public_routable_ip(addr):
            raise ValueError(f"SSRF safety block: '{hostname}' resolves to non-public IP space.")
        resolved.add(addr)
    return resolved


def _verify_connected_peer_ip(resp: httpx.Response, expected_ips: set[str]) -> None:
    """Reject connection if peer IP is non-public or shifted after pre-resolution (TOCTOU guard)."""
    stream = resp.extensions.get("network_stream")
    if stream is None:
        return
    peer = stream.get_extra_info("peername")
    if peer and isinstance(peer, tuple) and peer[0]:
        peer_ip = str(peer[0]).split("%")[0]
        if not _is_public_routable_ip(peer_ip):
            raise ValueError("SSRF safety block: connected peer resolved to non-public IP.")
        if expected_ips and peer_ip not in expected_ips:
            raise ValueError("SSRF safety block: DNS resolution changed between check and connect.")


def _normalize_name_parts(full_name: str) -> tuple[str, str]:
    tokens = [
        re.sub(r"[^a-z]", "", part.lower())
        for part in full_name.strip().split()
    ]
    tokens = [t for t in tokens if t and t not in {"dr", "mr", "ms", "prof"}]
    if not tokens:
        return ("founder", "team")
    if len(tokens) == 1:
        return (tokens[0], "")
    return (tokens[0], tokens[-1])


def _mask_local_part(local: str) -> str:
    if len(local) <= 1:
        return "*"
    return f"{local[0]}***"


def get_founder_email_research_sample() -> dict:
    """Load the curated, masked founder-email OSINT & canary-verification research sample."""
    if not RESEARCH_SAMPLE_PATH.exists():
        payload = {"researched_at": "", "methodology": "", "summary": {}, "records": []}
    else:
        payload = json.loads(RESEARCH_SAMPLE_PATH.read_text(encoding="utf-8"))
    startups_path = RESEARCH_SAMPLE_PATH.parent / "indian_startups.json"
    startups_count = 0
    if startups_path.exists():
        try:
            startups_count = len(json.loads(startups_path.read_text(encoding="utf-8")))
        except Exception:
            startups_count = 0
    payload["live_oss_coverage"] = {
        "oss_indexed_domains": sorted(OSS_SOURCE_SPECS.keys()),
        "oss_indexed_count": len(OSS_SOURCE_SPECS),
        "curated_startups_count": startups_count,
        "live_site_discovery_domains_count": startups_count,
    }
    return payload


def _lookup_research_for_domain(clean_domain: str) -> dict | None:
    data = get_founder_email_research_sample()
    for row in data.get("records", []):
        if str(row.get("domain", "")).lower() == clean_domain:
            return row
    return None


OSS_SOURCE_SPECS: dict[str, dict] = {
    "truefoundry.com": {
        "pypi": ["truefoundry"],
        "team_tokens": ["abhishek", "choudhary", "nikunj", "bajaj"],
    },
    "portkey.ai": {
        "npm": ["portkey-ai"],
        "github": [{"repo": "Portkey-AI/gateway", "author": "roh26it", "owner_name": "Rohit Agarwal"}],
        "team_tokens": ["rohit", "agarwal", "ayush", "garg", "roh26it"],
    },
    "composio.dev": {
        "npm": ["composio-core"],
        "github": [{"repo": "ComposioHQ/composio", "author": "karanvaidya", "owner_name": "Karan Vaidya"}],
        "team_tokens": ["karan", "vaidya", "soham", "ganatra", "sampark"],
    },
    "signoz.io": {
        "github": [{"repo": "SigNoz/signoz", "author": "ankitnayan", "owner_name": "Ankit Nayan"}],
        "team_tokens": ["ankit", "nayan", "pranay", "prateek", "ankitnayan"],
    },
    "getmaxim.ai": {
        "npm": ["@maximai/maxim-js"],
        "github": [{"repo": "maximhq/bifrost", "author": "akshaydeo", "owner_name": "Akshay Deo"}],
        "team_tokens": ["akshay", "deo", "vaibhavi", "gangwar", "akshaydeo"],
    },
    "appsmith.com": {
        "github": [{"repo": "appsmithorg/appsmith", "author": "abhisheknayak", "owner_name": "Abhishek Nayak"}],
        "team_tokens": ["abhishek", "nayak", "nikhil", "nandagopal", "arpit", "mohan"],
    },
    "hoppscotch.io": {
        "github": [{"repo": "hoppscotch/hoppscotch", "author": "liyasthomas", "owner_name": "Liyas Thomas"}],
        "team_tokens": ["liyas", "thomas", "liyasthomas"],
    },
    "hasura.io": {
        "github": [{"repo": "hasura/graphql-engine", "author": "coco98", "owner_name": "Tanmai Gopal"}],
        "team_tokens": ["tanmai", "gopal", "rajoshi"],
    },
    "raga.ai": {
        "pypi": ["ragaai-catalyst"],
        "team_tokens": ["gaurav", "agarwal", "kiran", "kedar", "dushyant", "siddhartha", "ritika", "vijay", "tushar", "rishabh"],
    },
    "100ms.live": {
        "npm": ["@100mslive/hms-video-react"],
        "team_tokens": ["kshitij", "gupta", "aniket", "yogesh", "eswar", "vishal", "saptarshi", "saikat"],
    },
    "chatwoot.com": {
        "github": [{"repo": "chatwoot/chatwoot", "author": "pranavrajs", "owner_name": "Pranav Raj"}],
        "team_tokens": ["pranav", "raj", "sojan", "jose", "pranavrajs"],
    },
    "keploy.io": {
        "npm": ["@keploy/sdk"],
        "team_tokens": ["neha", "gupta", "shubham", "jain", "nehagup"],
    },
    "frappe.io": {
        "github": [{"repo": "frappe/frappe", "author": "rmehta", "owner_name": "Rushabh Mehta"}],
        "pypi": ["frappe-bench"],
        "team_tokens": ["rushabh", "mehta", "nabin", "hait", "rmehta"],
    },
    "plane.so": {
        "github": [{"repo": "makeplane/plane", "author": "vihar", "owner_name": "Vihar Kurama"}],
        "team_tokens": ["vamsi", "vihar", "kurama"],
    },
    "tooljet.com": {
        "github": [{"repo": "ToolJet/ToolJet", "author": "arpitnath"}],
        "team_tokens": ["navaneeth", "arpit", "nath"],
    },
    "zerodha.com": {
        "github": [{"repo": "zerodha/pykiteconnect", "author": "knadh", "owner_name": "Kailash Nadh"}],
        "pypi": ["kiteconnect"],
        "team_tokens": ["nithin", "kamath", "kailash", "nadh", "knadh"],
    },
    "razorpay.com": {
        "npm": ["razorpay"],
        "team_tokens": ["harshil", "mathur", "shashank", "kumar", "vivek", "shindhe", "neha", "singhal"],
    },
    "postman.com": {
        "npm": ["newman"],
        "team_tokens": ["abhinav", "asthana", "abhijit", "kane", "ankit", "sobti"],
    },
    "devrev.ai": {
        "npm": ["@devrev/typescript-sdk"],
        "github": [{"repo": "devrev/enterprise-bench", "owner_name": "Dheeraj Pandey"}],
        "team_tokens": ["dheeraj", "pandey", "jhon", "acopiado", "mira", "mohammad", "mladenba", "suvamsa"],
    },
    "zoho.com": {
        "npm": ["zcrmsdk"],
        "alt_domains": ["zohocorp.com"],
        "team_tokens": ["sridhar", "vembu", "tony", "thomas", "shailesh", "davey"],
    },
    "cashfree.com": {
        "pypi": ["cashfree-pg"],
        "npm": ["cashfree-pg"],
        "team_tokens": ["akash", "sinha", "reeju", "datta"],
    },
    "chargebee.com": {
        "pypi": ["chargebee"],
        "npm": ["chargebee"],
        "team_tokens": ["krish", "subramanian", "rajaraman", "saravana", "thiyagarajan"],
    },
    "browserstack.com": {
        "npm": ["browserstack-local"],
        "team_tokens": ["ritesh", "arora", "nakul", "aggarwal"],
    },
    "paytm.com": {
        "npm": ["paytm-blink-checkout-react"],
        "team_tokens": ["vijay", "shekhar", "sharma"],
    },
}

_LIVE_DISCOVERY_CACHE: OrderedDict[str, tuple[float, list[dict[str, str]], bool]] = OrderedDict()
_LIVE_DISCOVERY_CACHE_MAXSIZE = 128
_LIVE_DISCOVERY_TTL_SECONDS = 600.0
_LIVE_DISCOVERY_LOCK = threading.Lock()
_EMAIL_PAIR_RE = re.compile(r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
_GENERIC_ROLE_PREFIXES = {
    "info",
    "support",
    "hello",
    "hi",
    "team",
    "contact",
    "sales",
    "media",
    "press",
    "privacy",
    "security",
    "legal",
    "careers",
    "jobs",
    "hr",
    "abuse",
    "noreply",
    "help",
    "care",
    "feedback",
    "reachus",
    "enterprise",
    "billing",
    "investors",
    "grievance",
    "developers",
    "dev",
    "dx",
    "api",
    "npm",
    "integration.dev",
    "pgp.automation",
    "admin",
    "founders",
    "cancellation",
    "cn-sales",
}
_ORG_NOISE_TOKENS = {
    "team",
    "inc",
    "llc",
    "ltd",
    "ai",
    "hq",
    "labs",
    "io",
    "dev",
    "org",
    "corp",
    "admin",
    "support",
    "official",
}


def _mask_email_address(email: str) -> str:
    local, dom = email.strip().split("@", 1)
    if "." in local:
        parts = [p for p in local.split(".") if p]
        masked_parts = [_mask_local_part(p) if len(p) > 1 else p for p in parts]
        return f"{'.'.join(masked_parts)}@{dom.lower()}"
    return f"{_mask_local_part(local)}@{dom.lower()}"


def _infer_pattern_from_address(email: str, clean_domain: str, display_name: str = "") -> str:
    local, dom = email.strip().lower().split("@", 1)
    if dom != clean_domain:
        return "Public personal address (outside company domain)"
    if "." in local:
        parts = [p for p in local.split(".") if p]
        if len(parts) >= 2 and len(parts[1]) == 1:
            return "{first}.{l}@{domain}"
        return "{first}.{last}@{domain}"
    first_tok, last_tok = _normalize_name_parts(display_name) if display_name.strip() else ("", "")
    if first_tok and last_tok:
        if local == f"{first_tok}{last_tok}":
            return "{first}{last}@{domain}"
        if local == f"{first_tok[0]}{last_tok}":
            return "{f}{last}@{domain}"
        if local == f"{first_tok}{last_tok[0]}":
            return "{first}{l}@{domain}"
        if local == first_tok:
            return "{first}@{domain}"
    if first_tok:
        if local == first_tok:
            return "{first}@{domain}"
        if local.startswith(first_tok) and len(local) == len(first_tok) + 1:
            return "{first}{l}@{domain}"
        if local.startswith(first_tok) and len(local) > len(first_tok) + 1:
            return "{first}{last}@{domain}"
        if len(local) >= 4 and len(local) > len(first_tok) and local.startswith(first_tok[0]):
            return "{f}{last}@{domain}"
    return "{first}@{domain}"


def _matches_founder_identity(
    first: str,
    last: str,
    author_label: str,
    handle_hint: str,
    local: str,
    *,
    verified_gh_owner: str = "",
) -> bool:
    """Whole-token and exact-format identity check rejecting substring coincidences (e.g. ann vs joanne)."""
    if not first or len(first) < 2:
        return False
    if verified_gh_owner:
        v_first, v_last = _normalize_name_parts(verified_gh_owner)
        if v_first == first and (not last or not v_last or v_last == last):
            return True

    label_tokens = [
        t for t in re.findall(r"[a-z0-9]+", author_label.lower()) if t not in _ORG_NOISE_TOKENS
    ]
    label_set = set(label_tokens)
    if len(label_tokens) >= 2:
        # When an explicit full name is present, require exact token agreement rather than handle/substring fallback.
        return first in label_set and (not last or last in label_set)

    local_lower = local.lower()
    if len(label_tokens) == 1 and label_tokens[0] != first and label_tokens[0] in _FIRST_NAME_CONFLICT_IGNORE:
        pass
    elif len(label_tokens) == 1:
        tok = label_tokens[0]
        if tok == first and not last:
            return True

    exact_locals = {first}
    if last:
        exact_locals.update(
            {
                f"{first}.{last}",
                f"{first}{last}",
                f"{first}_{last}",
                f"{first}-{last}",
                f"{first}.{last[0]}",
                f"{first}{last[0]}",
                f"{first[0]}{last}",
                f"{first[0]}.{last}",
            }
        )
    for tok_cand in (
        re.sub(r"[^a-z0-9]", "", handle_hint.lower()),
        re.sub(r"[^a-z0-9]", "", author_label.lower()),
    ):
        if last and (
            tok_cand == f"{first}{last}"
            or (
                len(tok_cand) >= len(first) + 2
                and tok_cand.startswith(first)
                and last.startswith(tok_cand[len(first) :])
            )
        ):
            return True

    if local_lower in exact_locals:
        # Avoid matching a distinct explicit single first name when local-part wasn't qualified by last name/initial
        if len(label_tokens) == 1 and label_tokens[0] not in exact_locals and local_lower == first and len(local_lower) < 5:
            return False
        return True

    local_tokens = set(re.findall(r"[a-z0-9]+", local_lower))
    if last and first in local_tokens and (last in local_tokens or last[0] in local_tokens):
        return True
    if not last and first in local_tokens:
        return True

    return False


_FIRST_NAME_CONFLICT_IGNORE = {"sampark", "truefoundry", "portkey", "composio", "signoz", "maxim", "appsmith", "hoppscotch", "hasura"}


def _fetch_safe_json(client: httpx.Client, url: str) -> tuple[int, dict | list | None]:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    expected_ips = _assert_public_routable_host(host)
    resp = client.get(url)
    _verify_connected_peer_ip(resp, expected_ips)
    if resp.status_code != 200:
        return resp.status_code, None
    return resp.status_code, resp.json()


def _fetch_domain_oss_records(clean_domain: str, spec: dict) -> tuple[list[dict[str, str]], bool]:
    """Fetch public PyPI/npm/GitHub records once per domain with bounded TTL/LRU caching."""
    now = time.monotonic()
    with _LIVE_DISCOVERY_LOCK:
        stale_keys = [
            k for k, (ts, _, _) in _LIVE_DISCOVERY_CACHE.items() if now - ts >= _LIVE_DISCOVERY_TTL_SECONDS
        ]
        for k in stale_keys:
            del _LIVE_DISCOVERY_CACHE[k]
        cached = _LIVE_DISCOVERY_CACHE.get(clean_domain)
        if cached is not None:
            _LIVE_DISCOVERY_CACHE.move_to_end(clean_domain)
            return list(cached[1]), cached[2]

    raw_records: list[dict[str, str]] = []
    had_network_error = False
    headers = {"User-Agent": "ReachMapDiscovery/1.0 (+https://github.com/VatsalRaina01/reachmap)"}
    try:
        with httpx.Client(follow_redirects=False, timeout=4.0, headers=headers) as client:
            for pkg in spec.get("pypi", []):
                url = f"https://pypi.org/pypi/{quote(pkg)}/json"
                try:
                    code, data = _fetch_safe_json(client, url)
                    if code == 200 and isinstance(data, dict):
                        info = data.get("info") or {}
                        fallback_lbl = str(info.get("author") or info.get("maintainer") or "")
                        for raw_field in (info.get("author_email") or "", info.get("maintainer_email") or ""):
                            field_str = str(raw_field).strip()
                            if not field_str:
                                continue
                            parsed_pairs = getaddresses([field_str])
                            if parsed_pairs:
                                for disp, addr in parsed_pairs:
                                    if "@" in addr:
                                        raw_records.append(
                                            {
                                                "source_kind": "PyPI live JSON",
                                                "source_url": url,
                                                "email": addr,
                                                "author_label": disp.strip() or fallback_lbl,
                                                "handle_hint": pkg,
                                                "verified_gh_owner": "",
                                            }
                                        )
                            else:
                                for addr in _EMAIL_PAIR_RE.findall(field_str):
                                    raw_records.append(
                                        {
                                            "source_kind": "PyPI live JSON",
                                            "source_url": url,
                                            "email": addr,
                                            "author_label": fallback_lbl,
                                            "handle_hint": pkg,
                                            "verified_gh_owner": "",
                                        }
                                    )
                except Exception:
                    had_network_error = True

            for pkg in spec.get("npm", []):
                url = f"https://registry.npmjs.org/{pkg}"
                try:
                    code, data = _fetch_safe_json(client, url)
                    if code == 200 and isinstance(data, dict):
                        items: list[dict] = []
                        if isinstance(data.get("author"), dict):
                            items.append(data["author"])
                        if isinstance(data.get("maintainers"), list):
                            items.extend(m for m in data["maintainers"] if isinstance(m, dict))
                        for entry in items[:6]:
                            addr = str(entry.get("email") or "").strip()
                            if addr:
                                raw_records.append(
                                    {
                                        "source_kind": "npm live registry",
                                        "source_url": url,
                                        "email": addr,
                                        "author_label": str(entry.get("name") or ""),
                                        "handle_hint": pkg,
                                        "verified_gh_owner": "",
                                    }
                                )
                except Exception:
                    had_network_error = True

            for gh in spec.get("github", []):
                repo = gh["repo"]
                author_login = gh.get("author", "")
                owner_name = gh.get("owner_name", "")
                query = f"?author={quote(author_login)}&per_page=3" if author_login else "?per_page=8"
                url = f"https://api.github.com/repos/{repo}/commits{query}"
                try:
                    code, data = _fetch_safe_json(client, url)
                    if code == 200 and isinstance(data, list):
                        for item in data[:5]:
                            commit_author = (item.get("commit") or {}).get("author") or {}
                            gh_user = str((item.get("author") or {}).get("login") or "")
                            addr = str(commit_author.get("email") or "").strip()
                            name_lbl = str(commit_author.get("name") or owner_name or "")
                            commit_url = str(item.get("html_url") or url)
                            verified_owner = (
                                owner_name
                                if author_login and gh_user.lower() == author_login.lower()
                                else ""
                            )
                            if addr:
                                raw_records.append(
                                    {
                                        "source_kind": "GitHub live commit",
                                        "source_url": commit_url,
                                        "email": addr,
                                        "author_label": name_lbl,
                                        "handle_hint": gh_user or author_login,
                                        "verified_gh_owner": verified_owner,
                                    }
                                )
                    elif code in {403, 429}:
                        had_network_error = True
                except Exception:
                    had_network_error = True
    except Exception:
        had_network_error = True

    if not had_network_error or raw_records:
        with _LIVE_DISCOVERY_LOCK:
            while len(_LIVE_DISCOVERY_CACHE) >= _LIVE_DISCOVERY_CACHE_MAXSIZE:
                _LIVE_DISCOVERY_CACHE.popitem(last=False)
            _LIVE_DISCOVERY_CACHE[clean_domain] = (now, list(raw_records), had_network_error)
            _LIVE_DISCOVERY_CACHE.move_to_end(clean_domain)
    return raw_records, had_network_error


def _discover_live_oss_emails(
    founder_name: str,
    clean_domain: str,
) -> tuple[list[LiveEmailDiscovery], str, bool]:
    """Run live HTTPS discovery on PyPI, npm, and GitHub commits with bounded domain caching and whole-token attribution."""
    spec = OSS_SOURCE_SPECS.get(clean_domain)
    if not spec:
        return [], "heuristic_only", False

    raw_records, had_network_error = _fetch_domain_oss_records(clean_domain, spec)
    first, last = _normalize_name_parts(founder_name)
    team_tokens = set(spec.get("team_tokens", []))
    alt_domains = {d.lower() for d in spec.get("alt_domains", [])}
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    discoveries: list[LiveEmailDiscovery] = []
    seen_pairs: set[tuple[str, str]] = set()

    for rec in raw_records:
        addr = rec["email"].strip().lower()
        if "@" not in addr or "noreply" in addr or "example." in addr or "sentry.io" in addr or ".ingest." in addr:
            continue
        local, dom = addr.split("@", 1)
        if not local or not dom or "+" in local:
            continue
        masked = _mask_email_address(addr)
        source_url = rec["source_url"]
        if (source_url, masked) in seen_pairs:
            continue
        seen_pairs.add((source_url, masked))

        author_label = rec["author_label"]
        handle_hint = rec["handle_hint"]
        verified_gh_owner = rec.get("verified_gh_owner", "")
        source_kind = rec["source_kind"]

        is_role_alias = (
            local in _GENERIC_ROLE_PREFIXES
            or local.replace("_", ".") in _GENERIC_ROLE_PREFIXES
            or local.split(".")[0] in {"support", "security", "integration", "pgp", "sales", "help", "info", "developers", "dx", "api", "npm"}
        )

        if is_role_alias:
            if dom == clean_domain or dom in alt_domains:
                discoveries.append(
                    LiveEmailDiscovery(
                        source_kind=source_kind,
                        source_url=source_url,
                        why_belongs=(
                            f"Live {source_kind} lists official corporate role alias {addr} "
                            "(kept strictly separate — does NOT disclose a founder email pattern)."
                        ),
                        masked_email=masked,
                        disclosed_email=addr,
                        candidate_pattern=addr,
                        evidence_tier="Public Role / Company Alias",
                        deliverability_label="Public role alias disclosed; founder address undisclosed",
                        fetched_at=fetched_at,
                    )
                )
            continue

        matches_queried = _matches_founder_identity(
            first,
            last,
            author_label,
            handle_hint,
            local,
            verified_gh_owner=verified_gh_owner,
        )
        local_tokens = set(re.findall(r"[a-z0-9]+", local))
        label_tokens = set(re.findall(r"[a-z0-9]+", author_label.lower()))
        handle_tok = re.sub(r"[^a-z0-9]", "", handle_hint.lower())
        matches_team = (dom == clean_domain or dom in alt_domains) and (
            bool(team_tokens & (local_tokens | label_tokens)) or (handle_tok in team_tokens) or dom == clean_domain
        )
        if dom not in ({clean_domain} | alt_domains) and not matches_queried:
            continue

        pattern_person = author_label
        if matches_queried and (not author_label or any(t in author_label.lower() for t in _ORG_NOISE_TOKENS)):
            pattern_person = founder_name
        pattern = _infer_pattern_from_address(addr, clean_domain, pattern_person)

        if dom == clean_domain and matches_queried:
            tier = "Public Disclosed Contact"
            deliverability = "Publicly disclosed; inbox not verified"
            why = (
                f"Live {source_kind} author metadata ({author_label or handle_hint}) matches "
                f"founder '{founder_name}' on verified corporate domain @{clean_domain}."
            )
        elif dom != clean_domain and matches_queried:
            tier = "Public Disclosed Personal Contact"
            deliverability = "Publicly disclosed personal contact; inbox not verified"
            why = (
                f"Live {source_kind} commit/profile identity ({author_label or handle_hint}) matches "
                f"founder '{founder_name}' directly (personal inbox outside @{clean_domain})."
            )
        elif dom == clean_domain and matches_team:
            tier = "Inferred Format from Team OSS"
            deliverability = "Team contact only; founder address not disclosed"
            why = (
                f"Live {source_kind} maintainer/committer ({author_label or handle_hint}) on @{clean_domain} "
                f"uses {pattern}, suggesting a possible pattern {pattern} for '{founder_name}' (founder inbox unverified)."
            )
        elif dom in alt_domains and matches_team:
            tier = "Public Role / Company Alias"
            deliverability = f"Engineering contact uses alternate corporate domain @{dom}; @{clean_domain} founder pattern unconfirmed"
            why = (
                f"Live {source_kind} maintainer ({author_label or handle_hint}) uses alternate corporate domain @{dom} "
                f"rather than @{clean_domain}; kept separate from @{clean_domain} founder guesses."
            )
            pattern = addr
        else:
            continue

        discoveries.append(
            LiveEmailDiscovery(
                source_kind=source_kind,
                source_url=source_url,
                why_belongs=why,
                masked_email=masked,
                disclosed_email=addr,
                candidate_pattern=pattern,
                evidence_tier=tier,
                deliverability_label=deliverability,
                fetched_at=fetched_at,
            )
        )

    if any(d.evidence_tier.startswith("Public Disclosed") for d in discoveries):
        status = "public_evidence"
    elif any(d.evidence_tier == "Inferred Format from Team OSS" for d in discoveries):
        status = "inferred_from_team_oss"
    elif any(d.evidence_tier == "Public Role / Company Alias" for d in discoveries):
        status = "public_role_alias"
    elif had_network_error:
        status = "inconclusive"
    else:
        status = "heuristic_only"

    return discoveries, status, had_network_error


def _render_pattern_address(pattern: str, founder_name: str, clean_domain: str) -> str:
    """Render an email address for a template pattern given founder name and domain."""
    first, last = _normalize_name_parts(founder_name)
    pattern_map = {
        "{first}@{domain}": f"{first}@{clean_domain}",
        "{first}.{last}@{domain}": f"{first}.{last}@{clean_domain}" if last else f"{first}@{clean_domain}",
        "{first}{last}@{domain}": f"{first}{last}@{clean_domain}" if last else f"{first}@{clean_domain}",
        "{first}.{l}@{domain}": f"{first}.{last[0]}@{clean_domain}" if last else f"{first}@{clean_domain}",
        "{f}{last}@{domain}": f"{first[0]}{last}@{clean_domain}" if last else f"{first}@{clean_domain}",
        "{first}{l}@{domain}": f"{first}{last[0]}@{clean_domain}" if last else f"{first}@{clean_domain}",
    }
    return pattern_map.get(pattern.lower().strip(), f"{first}@{clean_domain}")


def _select_actionable_contact(
    discoveries: list[LiveEmailDiscovery],
    founder_name: str,
    clean_domain: str,
) -> tuple[str, str, str, str]:
    """Select either a disclosed founder contact or an explicitly labeled team-pattern guess."""
    for hit in discoveries:
        if hit.evidence_tier == "Public Disclosed Contact" and hit.disclosed_email:
            return (
                hit.disclosed_email,
                "public_disclosed",
                f"Publicly disclosed in {hit.source_kind}; inbox not verified",
                hit.source_url,
            )
    for hit in discoveries:
        if hit.evidence_tier == "Public Disclosed Personal Contact" and hit.disclosed_email:
            return (
                hit.disclosed_email,
                "public_disclosed_personal",
                f"Publicly disclosed personal contact in {hit.source_kind}; inbox not verified",
                hit.source_url,
            )
    for hit in discoveries:
        if (
            hit.evidence_tier == "Inferred Format from Team OSS"
            and hit.candidate_pattern.endswith("@{domain}")
        ):
            constructed = _render_pattern_address(hit.candidate_pattern, founder_name, clean_domain)
            return (
                constructed,
                "pattern_guess",
                (
                    f"Pattern-based guess constructed from 1 public {hit.source_kind} team address "
                    f"({hit.disclosed_email}); founder address itself was NOT disclosed and pattern is unverified."
                ),
                hit.source_url,
            )
    return "", "", "", ""


def _unwrap_smtp_reply(reply: object) -> tuple[int, str]:
    """Extract numeric SMTP reply code and printable text cleanly."""
    if isinstance(reply, tuple) and len(reply) >= 2:
        code = int(reply[0])
        raw_msg = reply[1]
        text = raw_msg.decode("utf-8", errors="ignore").strip()[:80] if isinstance(raw_msg, (bytes, bytearray)) else str(raw_msg).strip()[:80]
        return code, text
    return 250, ""


def _probe_smtp_rcpt_canary(
    clean_domain: str,
    mx_hosts: list[str],
    candidate_address: str,
) -> tuple[bool, str, str]:
    """Safely run EHLO + MAIL FROM:<> + canary RCPT TO + target RCPT TO + QUIT (never DATA)."""
    if not mx_hosts:
        return False, "untested", "Skipped SMTP canary probe (no active MX host resolved)."
    mx_host = mx_hosts[0]
    try:
        _assert_public_routable_host(mx_host)
    except ValueError as exc:
        return False, "blocked", str(exc)

    probe_helo = (
        os.getenv("REACHMAP_PROBE_HELO_DOMAIN") or socket.getfqdn() or "localhost"
    ).strip() or "localhost"
    # Default to RFC 5321 null reverse-path MAIL FROM:<> so probes never spoof an unowned domain.
    probe_sender = os.getenv("REACHMAP_PROBE_SENDER", "").strip()

    try:
        smtp = smtplib.SMTP(mx_host, 25, timeout=5.0)
        try:
            ehlo_code, ehlo_msg = _unwrap_smtp_reply(smtp.ehlo(probe_helo))
            if not (200 <= ehlo_code < 300):
                return (
                    False,
                    "inconclusive",
                    f"SMTP pre-check stopped at EHLO ({ehlo_code}: {ehlo_msg}) on {mx_host}; zero recipient check run.",
                )
            mail_code, mail_msg = _unwrap_smtp_reply(smtp.mail(probe_sender))
            if not (200 <= mail_code < 300):
                return (
                    False,
                    "inconclusive",
                    f"SMTP pre-check stopped at MAIL FROM ({mail_code}: {mail_msg}) on {mx_host}; zero recipient check run.",
                )
            canary_code, canary_msg = _unwrap_smtp_reply(
                smtp.rcpt(f"reachmap-nonexistent-canary-98241@{clean_domain}")
            )
            if 400 <= canary_code < 500:
                return (
                    False,
                    "inconclusive",
                    f"Canary temporarily deferred ({canary_code}: {canary_msg}) on {mx_host}; server acceptance inconclusive.",
                )
            target_code, msg_str = _unwrap_smtp_reply(smtp.rcpt(candidate_address))
        finally:
            try:
                smtp.quit()
            except Exception:
                pass
        if 200 <= canary_code < 300:
            return (
                False,
                "catch_all",
                f"Canary returned {canary_code} (catch-all domain on {mx_host}); target returned {target_code} — SMTP cannot isolate a single recipient.",
            )
        if canary_code >= 500 and 200 <= target_code < 300:
            local, dom = candidate_address.split("@", 1)
            return (
                True,
                "non_catch_all",
                f"Live probe on {mx_host}: synthetic canary rejected ({canary_code}); {_mask_local_part(local)}@{dom} accepted by server ({target_code}: {msg_str}), delivery not confirmed. Zero email sent.",
            )
        return (
            False,
            "non_catch_all" if canary_code >= 500 else "inconclusive",
            f"Canary code={canary_code}, candidate code={target_code} on {mx_host} ({msg_str}); delivery not confirmed.",
        )
    except Exception as exc:
        return False, "probe_blocked", f"SMTP port-25 probe did not complete ({type(exc).__name__})."


def generate_email_candidates(
    founder_name: str,
    domain: str,
    live_discoveries: list[LiveEmailDiscovery] | None = None,
) -> list[EmailCandidate]:
    """Generate heuristic email permutations promoted dynamically by live OSS discovery evidence when found."""
    clean_domain = validate_public_hostname(domain)
    first, last = _normalize_name_parts(founder_name)
    research = _lookup_research_for_domain(clean_domain)
    saved_conv = str((research or {}).get("verified_format_convention", "")).lower().strip()
    saved_primary = saved_conv.split()[0] if saved_conv else ""

    public_by_pattern: dict[str, LiveEmailDiscovery] = {}
    team_by_pattern: dict[str, LiveEmailDiscovery] = {}
    for hit in live_discoveries or []:
        if not hit.candidate_pattern.endswith("@{domain}"):
            continue
        if hit.evidence_tier == "Public Disclosed Contact":
            public_by_pattern.setdefault(hit.candidate_pattern, hit)
        elif hit.evidence_tier == "Inferred Format from Team OSS":
            team_by_pattern.setdefault(hit.candidate_pattern, hit)

    has_live = bool(public_by_pattern or team_by_pattern)
    base_specs: list[tuple[str, str, str]] = [
        (
            "{first}@{domain}",
            f"{_mask_local_part(first)}@{clean_domain}",
            "Common early-stage founder inbox format.",
        ),
    ]
    if last:
        base_specs.extend(
            [
                (
                    "{first}.{last}@{domain}",
                    f"{_mask_local_part(first)}.{_mask_local_part(last)}@{clean_domain}",
                    "Heuristic format ordering only; no evidence this startup uses this pattern.",
                ),
                (
                    "{first}{last}@{domain}",
                    f"{_mask_local_part(first)}{_mask_local_part(last)}@{clean_domain}",
                    "Concatenated full-name format without dot separator.",
                ),
                (
                    "{f}{last}@{domain}",
                    f"{first[0]}{_mask_local_part(last)}@{clean_domain}",
                    "Alternative initial+last heuristic guess.",
                ),
                (
                    "{first}{l}@{domain}",
                    f"{_mask_local_part(first)}{last[0]}@{clean_domain}",
                    "Short-handle heuristic guess.",
                ),
                (
                    "{first}.{l}@{domain}",
                    f"{_mask_local_part(first)}.{last[0]}***@{clean_domain}",
                    "Alternative first + last-initial heuristic guess.",
                ),
            ]
        )

    ranked_rows: list[tuple[int, int, EmailCandidate]] = []
    for idx, (pattern, masked_addr, default_rat) in enumerate(base_specs):
        prefix = pattern.replace("@{domain}", "@")
        if pattern in public_by_pattern:
            hit = public_by_pattern[pattern]
            tier_rank = 0
            conf = f"Live OSS ({hit.source_kind})"
            rat = hit.why_belongs
        elif pattern in team_by_pattern:
            hit = team_by_pattern[pattern]
            tier_rank = 1
            conf = f"Live Team OSS Inferred ({hit.source_kind})"
            rat = hit.why_belongs
        elif saved_primary.startswith(prefix):
            tier_rank = 2
            conf = "Saved Benchmark Convention"
            rat = (
                "Matches pre-recorded static benchmark convention; live OSS lookup did not re-confirm here."
                if not has_live
                else f"Matches pre-recorded static benchmark convention ({prefix})."
            )
        else:
            tier_rank = 3
            conf = "Heuristic Pattern Only"
            rat = default_rat

        ranked_rows.append(
            (
                tier_rank,
                idx,
                EmailCandidate(
                    pattern=pattern,
                    masked_example=masked_addr,
                    confidence=conf,
                    rationale=rat,
                ),
            )
        )

    ranked_rows.sort(key=lambda row: (row[0], row[1]))
    candidates = [row[2] for row in ranked_rows]
    candidates.append(
        EmailCandidate(
            pattern="founders@{domain}",
            masked_example=f"founders@{clean_domain}",
            confidence="Generic alias guess (unverified)",
            rationale="Generic team alias; not confirmed unless listed publicly.",
        )
    )
    return candidates


def _infer_provider(mx_hosts: list[str]) -> str:
    joined = " ".join(mx_hosts).lower()
    if not joined:
        return "None / Unreachable"
    if "google" in joined or "gmail" in joined or "aspmx" in joined:
        return "Google Workspace"
    if "outlook" in joined or "protection.outlook.com" in joined:
        return "Microsoft 365"
    if "zoho" in joined:
        return "Zoho Mail"
    if "amazonses" in joined:
        return "Amazon SES"
    if "pphosted" in joined or "proofpoint" in joined:
        return "Proofpoint / Enterprise"
    if "proton" in joined:
        return "Proton Mail"
    return "Custom / Other MX"


def _make_resolver() -> dns.resolver.Resolver:
    try:
        resolver = dns.resolver.Resolver(configure=False)
        resolver.nameservers = ["1.1.1.1", "8.8.8.8"]
    except Exception:
        resolver = dns.resolver.Resolver()
    resolver.timeout = 2.5
    resolver.lifetime = 4.0
    return resolver


@lru_cache(maxsize=128)
def lookup_domain_dns(domain: str) -> dict:
    """Resolve MX, SPF, and DMARC records safely with TCP fallback for large TXT records."""
    clean_domain = _clean_domain(domain)
    resolver = _make_resolver()

    mx_hosts: list[str] = []
    mx_valid = False
    has_spf = False
    has_dmarc = False
    error_note = ""

    try:
        mx_answers = resolver.resolve(clean_domain, "MX")
        sorted_mx = sorted(mx_answers, key=lambda r: int(r.preference))
        mx_hosts = [str(r.exchange).rstrip(".") for r in sorted_mx]
        mx_valid = len(mx_hosts) > 0
    except Exception as exc:
        error_note = f"MX lookup note: {type(exc).__name__}"

    for use_tcp in (False, True):
        try:
            txt_answers = resolver.resolve(clean_domain, "TXT", tcp=use_tcp)
            for rdata in txt_answers:
                txt = "".join(part.decode("utf-8", errors="ignore") for part in rdata.strings)
                if "v=spf1" in txt.lower():
                    has_spf = True
                    break
            break
        except Exception:
            continue

    try:
        dmarc_answers = resolver.resolve(f"_dmarc.{clean_domain}", "TXT")
        for rdata in dmarc_answers:
            txt = "".join(part.decode("utf-8", errors="ignore") for part in rdata.strings)
            if "v=dmarc1" in txt.lower():
                has_dmarc = True
                break
    except Exception:
        pass

    provider = _infer_provider(mx_hosts)
    catch_all_risk = (
        "High (Google Workspace / M365 frequently accept-all or tarpit unauthenticated SMTP probes)"
        if provider in {"Google Workspace", "Microsoft 365"}
        else "Moderate"
    )
    if not mx_valid:
        catch_all_risk = "N/A (No active MX found or DNS unreachable)"

    return {
        "mx_valid": mx_valid,
        "mx_hosts": mx_hosts[:4],
        "inferred_provider": provider,
        "has_spf": has_spf,
        "has_dmarc": has_dmarc,
        "catch_all_risk": catch_all_risk,
        "error_note": error_note,
    }


@lru_cache(maxsize=128)
def lookup_public_mailto(domain: str) -> list[str]:
    """Politely check homepage for publicly posted mailto: aliases with peer-IP TOCTOU guard."""
    clean_domain = validate_public_hostname(domain)
    allowed_ips = _assert_public_routable_host(clean_domain)
    target_url = f"https://{clean_domain}"
    try:
        with httpx.Client(
            follow_redirects=False,
            timeout=3.5,
            headers={"User-Agent": "ReachMapCheck/1.0 (read-only)"},
        ) as client:
            resp = client.get(target_url)
            _verify_connected_peer_ip(resp, allowed_ips)
            if resp.status_code in {301, 302, 307, 308}:
                loc = resp.headers.get("location", "")
                parsed = urlparse(loc)
                if parsed.scheme == "https" and parsed.netloc:
                    redir_host = validate_public_hostname(parsed.netloc)
                    if redir_host == clean_domain or redir_host.endswith(f".{clean_domain}"):
                        redir_ips = _assert_public_routable_host(redir_host)
                        resp = client.get(loc)
                        _verify_connected_peer_ip(resp, redir_ips)
            if 200 <= resp.status_code < 300:
                raw = MAILTO_RE.findall(resp.text[:120000])
                masked: list[str] = []
                for addr in sorted({a.lower() for a in raw})[:3]:
                    local, dom = addr.split("@", 1)
                    masked.append(f"{_mask_local_part(local)}@{dom}")
                return masked
    except Exception:
        pass
    return []


def verify_email_pattern(
    founder_name: str,
    domain: str,
    run_live_dns: bool = True,
    allowed_live_domains: set[str] | None = None,
    probe_smtp_rcpt: bool = False,
) -> EmailVerifyResult:
    """Return candidate patterns, DNS health, researched OSS sources, and optional non-sending SMTP canary probe."""
    clean_domain = validate_public_hostname(domain)
    research = _lookup_research_for_domain(clean_domain)
    discovery_sources: list[dict[str, str]] = []
    oss_research_note = ""
    if research:
        discovery_sources = [
            {
                "channel": str(research.get("discovery_channel", "")),
                "identity_url": str(research.get("founder_identity_url", "")),
                "discovery_url": str(research.get("email_discovery_url", "")),
                "masked_email": str(research.get("masked_email", "")),
                "status": str(research.get("status", "")),
                "notes": str(research.get("notes", "")),
            }
        ]
        oss_research_note = (
            f"Curated static benchmark ({research.get('company')}, recorded offline — reference only): "
            f"{research.get('notes')}"
        )

    if not run_live_dns:
        candidates = generate_email_candidates(founder_name, clean_domain)
        return EmailVerifyResult(
            domain=clean_domain,
            founder_name=founder_name,
            candidates=candidates,
            dns_checked=False,
            recipient_accepted=False,
            mx_valid=False,
            inferred_provider="Skipped (offline mode)",
            catch_all_risk="Unknown (live DNS skipped)",
            catch_all_status="untested",
            discovery_status="heuristic_only",
            live_discoveries=[],
            oss_research_note=oss_research_note,
            discovery_sources=discovery_sources,
            verification_scope="Pattern order heuristics only; live DNS, live OSS queries, and SMTP were skipped.",
            verification_note="Pattern generation ran offline without DNS or HTTP calls.",
            cost_tiers=COST_TIERS,
        )

    if allowed_live_domains is not None and clean_domain not in allowed_live_domains:
        raise ValueError(
            f"Domain '{clean_domain}' is outside the {len(allowed_live_domains)} curated startup domains. Live network checks are "
            "restricted to curated startup domains; toggle off 'Live DNS lookup' for offline patterns."
        )
    allowed_ips = _assert_public_routable_host(clean_domain)
    dns_info = lookup_domain_dns(clean_domain)
    public_contacts = lookup_public_mailto(clean_domain)
    live_discoveries, discovery_status, oss_net_err = _discover_live_oss_emails(founder_name, clean_domain)

    # Also check /.well-known/security.txt politely within the curated domain allowlist (with TOCTOU IP guard)
    sec_role_urls: list[tuple[str, str, str]] = []
    try:
        with httpx.Client(follow_redirects=False, timeout=2.5, headers={"User-Agent": "ReachMapCheck/1.0"}) as client:
            sec_url = f"https://{clean_domain}/.well-known/security.txt"
            sec_resp = client.get(sec_url)
            _verify_connected_peer_ip(sec_resp, allowed_ips)
            if sec_resp.status_code in {301, 302, 307, 308}:
                loc = sec_resp.headers.get("location", "")
                parsed = urlparse(loc)
                if parsed.scheme == "https" and parsed.netloc:
                    redir_host = validate_public_hostname(parsed.netloc)
                    if redir_host == clean_domain or redir_host.endswith(f".{clean_domain}"):
                        redir_ips = _assert_public_routable_host(redir_host)
                        sec_resp = client.get(loc)
                        _verify_connected_peer_ip(sec_resp, redir_ips)
                        sec_url = loc
            if 200 <= sec_resp.status_code < 300:
                raw_sec = sorted(
                    {
                        x.lower()
                        for x in (
                            MAILTO_RE.findall(sec_resp.text[:25000])
                            + _EMAIL_PAIR_RE.findall(sec_resp.text[:25000])
                        )
                    }
                )
                for e in raw_sec[:2]:
                    local_e, dom_e = e.split("@", 1)
                    if "sentry.io" in dom_e or ".ingest." in dom_e or "example." in dom_e:
                        continue
                    masked_e = f"{_mask_local_part(local_e)}@{dom_e}"
                    if masked_e not in public_contacts and f"{masked_e} (security.txt)" not in public_contacts:
                        public_contacts.append(f"{masked_e} (security.txt)")
                    sec_role_urls.append((e, sec_url, "Official security.txt"))
    except Exception:
        pass

    seen_disc = {(d.disclosed_email or d.masked_email).lower() for d in live_discoveries}
    fetched_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for raw_addr, src_url, src_kind in sec_role_urls:
        if raw_addr.lower() in seen_disc:
            continue
        seen_disc.add(raw_addr.lower())
        live_discoveries.append(
            LiveEmailDiscovery(
                source_kind=src_kind,
                source_url=src_url,
                why_belongs=(
                    f"Disclosed publicly in {src_kind} ({src_url}); kept strictly separate as a company/security "
                    "role alias — does NOT disclose a founder inbox or name format."
                ),
                masked_email=_mask_email_address(raw_addr),
                disclosed_email=raw_addr,
                candidate_pattern=raw_addr,
                evidence_tier="Public Role / Company Alias",
                deliverability_label="Public role alias disclosed; founder address undisclosed",
                fetched_at=fetched_now,
            )
        )

    if discovery_status == "heuristic_only" and any(
        d.evidence_tier == "Public Role / Company Alias" for d in live_discoveries
    ):
        discovery_status = "public_role_alias"

    candidates = generate_email_candidates(founder_name, clean_domain, live_discoveries=live_discoveries)

    recipient_accepted = False
    catch_all_status = "untested"
    smtp_probe_note = "SMTP RCPT TO canary probe disabled (toggle 'Run safe SMTP canary probe' to test)."
    if probe_smtp_rcpt and dns_info["mx_valid"]:
        top_pattern = candidates[0].pattern.lower() if candidates else ""
        primary_addr = _render_pattern_address(top_pattern, founder_name, clean_domain)
        recipient_accepted, catch_all_status, smtp_probe_note = _probe_smtp_rcpt_canary(
            clean_domain, dns_info["mx_hosts"], primary_addr
        )

    if recipient_accepted:
        note = (
            f"Live non-sending ESMTP canary on {clean_domain} ({dns_info['inferred_provider']}): synthetic canary rejected (550) "
            f"and candidate accepted by server at probe time ({smtp_probe_note}); inbox delivery not confirmed."
        )
    elif dns_info["mx_valid"]:
        if catch_all_status == "probe_blocked":
            note = (
                f"Live DNS confirms active MX on {clean_domain} ({dns_info['inferred_provider']}), while outbound port-25 SMTP probing is blocked in this host environment. "
                + (
                    f"Live HTTPS OSS checks returned {len(live_discoveries)} source-backed lead(s) ({discovery_status})."
                    if live_discoveries
                    else "Pre-recorded 10-startup study rows below are reference benchmarks, not live port-25 checks."
                )
            )
        else:
            note = (
                f"Live DNS confirms active MX on {clean_domain} ({dns_info['inferred_provider']}). "
                + (
                    f"Live PyPI/npm/GitHub checks found {len(live_discoveries)} public lead(s) ({discovery_status})."
                    if live_discoveries
                    else "No public founder email found via live endpoints for this domain; treat candidates as heuristic guesses."
                )
            )
    else:
        note = dns_info["error_note"] or "No MX record found or DNS blocked in current environment."

    if oss_net_err and not live_discoveries and discovery_status == "heuristic_only":
        discovery_status = "inconclusive"

    actionable_email, actionable_kind, actionable_status, actionable_source_url = _select_actionable_contact(
        live_discoveries, founder_name, clean_domain
    )

    return EmailVerifyResult(
        domain=clean_domain,
        founder_name=founder_name,
        candidates=candidates,
        dns_checked=True,
        recipient_accepted=recipient_accepted,
        mx_valid=dns_info["mx_valid"],
        mx_hosts=dns_info["mx_hosts"],
        inferred_provider=dns_info["inferred_provider"],
        has_spf=dns_info["has_spf"],
        has_dmarc=dns_info["has_dmarc"],
        catch_all_risk=dns_info["catch_all_risk"],
        catch_all_status=catch_all_status,
        smtp_probe_note=smtp_probe_note,
        discovery_status=discovery_status,
        actionable_email=actionable_email,
        actionable_kind=actionable_kind,
        actionable_status=actionable_status,
        actionable_source_url=actionable_source_url,
        live_discoveries=live_discoveries,
        oss_research_note=oss_research_note,
        discovery_sources=discovery_sources,
        public_contacts=public_contacts,
        verification_scope=(
            "Live checks ran DNS MX/SPF/DMARC, homepage/.well-known/security.txt, and real-time HTTPS PyPI/npm/GitHub lookups (for curated OSS startups)"
            + (" plus non-sending SMTP RCPT TO canary check." if probe_smtp_rcpt else "; SMTP probe disabled.")
        ),
        verification_note=note,
        cost_tiers=COST_TIERS,
    )
