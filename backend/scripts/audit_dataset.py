"""Reproducible audit script for ReachMap's curated Indian startup dataset.

Runs polite HTTP reachability checks and read-only DNS (MX/SPF/DMARC) checks
against every curated startup domain, saving measured results to data/dataset_audit_report.json.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.email_finder import lookup_domain_dns  # noqa: E402


STARTUPS_PATH = ROOT_DIR / "data" / "indian_startups.json"
REPORT_PATH = ROOT_DIR / "data" / "dataset_audit_report.json"
MAILTO_RE = re.compile(r"mailto:([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})", re.IGNORECASE)


def audit_all() -> dict:
    startups = json.loads(STARTUPS_PATH.read_text(encoding="utf-8"))
    records: list[dict] = []
    providers: Counter[str] = Counter()
    mx_valid_count = 0
    spf_count = 0
    dmarc_count = 0
    http_ok_count = 0
    public_mailto_count = 0

    headers = {"User-Agent": "ReachMapDatasetAudit/1.0 (read-only verification)"}

    with httpx.Client(follow_redirects=True, timeout=6.0, headers=headers) as client:
        for s in startups:
            domain = s["domain"]
            website = s["website"]
            dns_info = lookup_domain_dns(domain)

            http_status: int | str = "error"
            final_url = website
            public_contacts: list[str] = []

            try:
                resp = client.get(website)
                http_status = resp.status_code
                final_url = str(resp.url)
                if 200 <= resp.status_code < 400:
                    http_ok_count += 1
                    found = MAILTO_RE.findall(resp.text[:150000])
                    public_contacts = sorted({m.lower() for m in found})[:3]
                    if public_contacts:
                        public_mailto_count += 1
            except Exception as exc:
                http_status = type(exc).__name__

            if dns_info["mx_valid"]:
                mx_valid_count += 1
            if dns_info["has_spf"]:
                spf_count += 1
            if dns_info["has_dmarc"]:
                dmarc_count += 1
            providers[dns_info["inferred_provider"]] += 1

            w_host = urlparse(website).netloc.lower().removeprefix("www.")
            f_host = urlparse(final_url).netloc.lower().removeprefix("www.")
            redirect_host_changed = bool(final_url and w_host != f_host)

            records.append(
                {
                    "id": s["id"],
                    "company": s["company"],
                    "domain": domain,
                    "website": website,
                    "final_url": final_url,
                    "redirect_host_changed": redirect_host_changed,
                    "http_status": http_status,
                    "mx_valid": dns_info["mx_valid"],
                    "mx_hosts": dns_info["mx_hosts"],
                    "inferred_provider": dns_info["inferred_provider"],
                    "has_spf": dns_info["has_spf"],
                    "has_dmarc": dns_info["has_dmarc"],
                    "public_mailto_found": public_contacts,
                }
            )
            print(
                f"{s['company']:15} | HTTP={str(http_status):15} | MX={str(dns_info['mx_valid']):5} "
                f"| {dns_info['inferred_provider']:16} | SPF={str(dns_info['has_spf']):5} "
                f"| DMARC={str(dns_info['has_dmarc']):5} | mailto={len(public_contacts)}"
            )

    summary = {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "total_startups": len(startups),
        "http_reachable_2xx_3xx": http_ok_count,
        "redirect_host_changed_count": sum(1 for r in records if r["redirect_host_changed"]),
        "mx_valid_domains": mx_valid_count,
        "spf_present_domains": spf_count,
        "dmarc_present_domains": dmarc_count,
        "public_mailto_on_homepage": public_mailto_count,
        "mail_provider_breakdown": dict(providers),
        "note": (
            "DNS MX/SPF/DMARC confirms domain-level mail infrastructure only; "
            "it does NOT confirm individual founder mailbox existence or catch-all status."
        ),
        "records": records,
    }
    REPORT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSaved audit report -> {REPORT_PATH}")
    print(
        f"Summary: {len(startups)} startups | HTTP OK: {http_ok_count} | "
        f"MX Valid: {mx_valid_count} | SPF: {spf_count} | DMARC: {dmarc_count} | "
        f"Public mailto: {public_mailto_count}"
    )
    print("Providers:", dict(providers))
    return summary


if __name__ == "__main__":
    audit_all()
