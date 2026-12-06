import type { StartupRecord } from "../types";

export interface CitationSummary {
  hasFieldSources: boolean;
  mappedCount: number;
  matchedCount: number;
  founderStatus: "html_tokens_screened" | "partial" | "link_only" | "unmapped";
  founderLabel: string;
  badgeText: string;
  shortBadgeText: string;
  evidenceBanner: string;
  tone: "blue" | "amber" | "slate";
}

function isPassingCheck(status?: string): boolean {
  return (
    status === "html_tokens_screened" ||
    status === "html_keywords_matched" ||
    status === "content_matched"
  );
}

export function fieldCheckStatusLabel(status?: string): { text: string; matched: boolean } {
  if (isPassingCheck(status)) {
    return { text: "HTML tokens screened", matched: true };
  }
  if (status === "http_ok_partial_match") {
    return { text: "Partial HTML tokens", matched: false };
  }
  if (status === "url_unreachable") {
    return { text: "URL unreachable", matched: false };
  }
  if (status === "http_ok_token_not_found") {
    return { text: "Link only", matched: false };
  }
  if (status === "unmapped") {
    return { text: "Unmapped", matched: false };
  }
  return { text: "Link provided", matched: false };
}

export function summarizeCitations(startup: StartupRecord): CitationSummary {
  const fieldSources = startup.field_sources || {};
  const fieldChecks = startup.field_checks || {};
  const fields = Object.keys(fieldSources);
  const mappedCount = fields.length;
  const hasFieldSources = mappedCount > 0;

  if (!hasFieldSources) {
    return {
      hasFieldSources: false,
      mappedCount: 0,
      matchedCount: 0,
      founderStatus: "unmapped",
      founderLabel: "Founder Unmapped",
      badgeText: "URL Check Only (Claims Unmapped)",
      shortBadgeText: "URL-only",
      evidenceBanner:
        "Screening status: Homepage URL Reachability Only — founder, city, stage, and focus claims are unmapped static notes.",
      tone: "slate",
    };
  }

  const matchedCount = fields.filter((f) => isPassingCheck(fieldChecks[f])).length;
  const founderHasLink = Boolean(fieldSources.founder?.length);
  const fCheck = fieldChecks.founder;
  const founderStatus: CitationSummary["founderStatus"] = isPassingCheck(fCheck)
    ? "html_tokens_screened"
    : fCheck === "http_ok_partial_match"
    ? "partial"
    : founderHasLink
    ? "link_only"
    : "unmapped";

  const founderLabel =
    founderStatus === "html_tokens_screened"
      ? "Founder+Role Co-Located"
      : founderStatus === "partial"
      ? "Founder Name Only"
      : founderStatus === "link_only"
      ? "Founder Link Only"
      : "Founder Unmapped";

  const fullMatch =
    matchedCount === mappedCount && mappedCount >= 4 && founderStatus === "html_tokens_screened";
  if (fullMatch) {
    return {
      hasFieldSources: true,
      mappedCount,
      matchedCount,
      founderStatus,
      founderLabel,
      badgeText: `Automated Screening: ${matchedCount}/${mappedCount} Fields (${founderLabel})`,
      shortBadgeText: `${matchedCount}/${mappedCount} Screened`,
      evidenceBanner: `Automated HTML Screening (${matchedCount}/${mappedCount} fields matched target keyword windows; ${founderLabel}). Screening aid only—inspect linked pages below before relying on claims.`,
      tone: "blue",
    };
  }

  return {
    hasFieldSources: true,
    mappedCount,
    matchedCount,
    founderStatus,
    founderLabel,
    badgeText: `Automated Screening: ${matchedCount}/${mappedCount} Passed (${mappedCount} Linked · ${founderLabel})`,
    shortBadgeText: `${matchedCount}/${mappedCount} Screened`,
    evidenceBanner: `Automated HTML Screening (Partial — ${matchedCount}/${mappedCount} mapped fields passed; ${founderLabel}). Missing/partial fields are flagged below; review sources manually.`,
    tone: "amber",
  };
}

export function recentFocusLabel(startup: StartupRecord): {
  label: string;
  matched: boolean;
} {
  const st = startup.field_checks?.recent_hook;
  const hasUrl = Boolean(startup.field_sources?.recent_hook?.length);
  if (hasUrl && isPassingCheck(st)) {
    return { label: "Recent focus (HTML passage screened): ", matched: true };
  }
  if (hasUrl) {
    return {
      label: "Recent focus (link provided — HTML screening incomplete): ",
      matched: false,
    };
  }
  return { label: "Recent focus (unverified static note — not cited): ", matched: false };
}
