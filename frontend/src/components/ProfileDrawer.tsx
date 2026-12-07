import { useEffect, useRef, useState } from "react";
import {
  Building2,
  CheckCircle2,
  ExternalLink,
  GraduationCap,
  Loader2,
  Mail,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { api } from "../api";
import type { EmailVerifyResult, MatchedStartup } from "../types";
import {
  fieldCheckStatusLabel,
  recentFocusLabel,
  summarizeCitations,
} from "../utils/citations";

interface ProfileDrawerProps {
  match: MatchedStartup | null;
  ollamaReachable: boolean;
  ollamaModel: string;
  useOllama: boolean;
  onToggleOllama: (val: boolean) => void;
  onClose: () => void;
  onDraftSingle: (startupId: string, useOllamaOverride?: boolean) => Promise<void>;
}

export function ProfileDrawer({
  match,
  ollamaReachable,
  ollamaModel,
  useOllama,
  onToggleOllama,
  onClose,
  onDraftSingle,
}: ProfileDrawerProps) {
  const [verifyInfo, setVerifyInfo] = useState<EmailVerifyResult | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [verifyError, setVerifyError] = useState("");
  const [draftError, setDraftError] = useState("");
  const drawerRef = useRef<HTMLDivElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const openStartupId = match?.startup.id || null;

  useEffect(() => {
    setVerifyInfo(null);
    setVerifyError("");
    setDraftError("");
  }, [openStartupId]);

  useEffect(() => {
    if (!openStartupId || typeof document === "undefined") return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onCloseRef.current();
        return;
      }
      if (e.key === "Tab" && drawerRef.current) {
        const focusables = drawerRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (previousFocusRef.current && typeof previousFocusRef.current.focus === "function") {
        previousFocusRef.current.focus();
      }
    };
  }, [openStartupId]);

  if (!match) return null;

  const { startup, score_breakdown } = match;
  const { founder } = startup;
  const citation = summarizeCitations(startup);

  const handleRunVerify = async () => {
    setVerifying(true);
    setVerifyError("");
    try {
      const res = await api.verifyEmailPattern(founder.name, startup.domain, true);
      setVerifyInfo(res);
    } catch (err) {
      setVerifyError(err instanceof Error ? err.message : "DNS/MX check failed.");
    } finally {
      setVerifying(false);
    }
  };

  const handleDraft = async () => {
    setDrafting(true);
    setDraftError("");
    try {
      await onDraftSingle(startup.id, useOllama);
      onClose();
    } catch (err) {
      setDraftError(err instanceof Error ? err.message : "Could not generate draft.");
    } finally {
      setDrafting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-slate-900/25 backdrop-blur-[1px]"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={drawerRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-founder-heading"
        tabIndex={-1}
        className="w-full max-w-xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col focus:outline-none min-w-0"
      >
        {/* Header */}
        <div className="px-4 sm:px-6 py-4 border-b border-slate-100 flex items-start justify-between gap-3 sm:gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                title={match.score_note}
                className="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-semibold"
              >
                Rank #{match.rank} · Pool Index {match.match_score}/100 (relative)
              </span>
              <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-xs">
                {startup.stage}
              </span>
              <span
                className={`px-2 py-0.5 rounded-md text-[11px] font-medium ${
                  citation.tone === "blue"
                    ? "bg-[#EEF3FF] text-[#1D4ED8]"
                    : citation.tone === "amber"
                    ? "bg-amber-50 text-amber-800 border border-amber-200"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                {citation.badgeText}
              </span>
            </div>
            <h2
              id="drawer-founder-heading"
              className="font-serif text-2xl font-medium text-slate-900 mt-1.5"
            >
              {founder.name}
            </h2>
            <p className="text-sm text-slate-600">
              {founder.role} at{" "}
              <a
                href={startup.website}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-[#0A45FF] hover:underline inline-flex items-center gap-1"
              >
                {startup.company}
                <ExternalLink className="w-3 h-3" />
              </a>{" "}
              · {startup.hq_city}
            </p>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            aria-label="Close founder drawer"
            onClick={onClose}
            className="p-2 rounded-xl text-slate-600 hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF]"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-6 min-w-0">
          {/* Why Relevant */}
          <div className="rounded-xl bg-[#EEF3FF]/60 border border-[#DBE6FE] p-4 space-y-2">
            <div className="text-xs font-semibold text-[#1D4ED8] flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              Why {founder.name.split(" ")[0]} is relevant to you
            </div>
            <p className="text-xs text-slate-700 leading-relaxed">{match.match_reason}</p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {match.connection_pills.map((p) => (
                <span
                  key={p}
                  className="px-2.5 py-0.5 rounded-full bg-white text-[#1D4ED8] border border-[#DBE6FE] text-[11px] font-medium"
                >
                  {p}
                </span>
              ))}
            </div>
          </div>

          {/* Prominent Provenance Notice + Startup Overview */}
          <div className="space-y-2">
            <div
              className={`rounded-xl border px-3 py-2 text-[11px] ${
                citation.tone === "blue"
                  ? "border-[#DBE6FE] bg-[#EEF3FF]/50 text-[#1D4ED8]"
                  : "border-amber-200 bg-amber-50/80 text-amber-900"
              }`}
            >
              {citation.evidenceBanner}
            </div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
              About {startup.company}
            </h3>
            <p className="text-sm text-slate-800 leading-relaxed">{startup.one_liner}</p>
            <p className="text-xs text-slate-600 bg-slate-50 border border-slate-100 rounded-xl p-3">
              <span className="font-semibold text-slate-800">Why work here: </span>
              {startup.why_work_here}
            </p>
            <p className="text-xs text-slate-600 bg-slate-50 border border-slate-100 rounded-xl p-3">
              <span
                className={`font-semibold ${
                  recentFocusLabel(startup).matched ? "text-slate-800" : "text-amber-800"
                }`}
              >
                {recentFocusLabel(startup).label}
              </span>
              {startup.recent_hook}
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {startup.tech_stack.map((tech) => {
                const isShared = match.shared_skills.includes(tech);
                return (
                  <span
                    key={tech}
                    className={`px-2 py-0.5 rounded-md text-[11px] font-medium ${
                      isShared
                        ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {tech}
                  </span>
                );
              })}
            </div>
          </div>

          {/* Experience Timeline */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                Founder Experience
              </h3>
              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-medium">
                Unverified bio note · omitted from ranking & drafts
              </span>
            </div>
            <p className="text-xs text-slate-600">{founder.bio}</p>
            <div className="space-y-3">
              {founder.experience_timeline.map((exp, idx) => (
                <div key={idx} className="flex items-start gap-3">
                  <div className="w-8 h-8 rounded-lg bg-slate-100 border border-slate-200 flex items-center justify-center shrink-0">
                    <Building2 className="w-4 h-4 text-slate-600" />
                  </div>
                  <div className="text-xs">
                    <div className="font-semibold text-slate-900">{exp.title}</div>
                    <div className="text-slate-600">{exp.org}</div>
                    <div className="text-slate-600">
                      {exp.period} · {exp.location}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Education */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                Education
              </h3>
              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-medium">
                Unverified bio summary · not ranked or drafted
              </span>
            </div>
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-lg bg-slate-100 border border-slate-200 flex items-center justify-center shrink-0">
                <GraduationCap className="w-4 h-4 text-slate-600" />
              </div>
              <div className="text-xs">
                <div className="font-medium text-slate-800">{founder.education}</div>
                <div className="text-slate-600 mt-0.5">
                  Interests: {founder.interests.join(" · ")}
                </div>
              </div>
            </div>
          </div>

          {/* Hybrid RRF Breakdown */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-2">
            <div className="text-xs font-semibold text-slate-700">
              Hybrid RRF Ranking Breakdown
            </div>
            <div className="grid grid-cols-3 gap-3 text-xs">
              <div>
                <div className="text-slate-600">MiniLM Semantic</div>
                <div className="font-semibold text-slate-800 tabular-nums">
                  {score_breakdown.semantic_score}
                </div>
              </div>
              <div>
                <div className="text-slate-600">BM25 Lexical</div>
                <div className="font-semibold text-slate-800 tabular-nums">
                  {score_breakdown.lexical_bm25_score}
                </div>
              </div>
              <div>
                <div className="text-slate-600">Affinity Overlap</div>
                <div className="font-semibold text-slate-800 tabular-nums">
                  {score_breakdown.affinity_score}
                </div>
              </div>
            </div>
          </div>

          {/* Email Pattern & Live DNS/MX Verification */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-semibold text-slate-800 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-[#0A45FF]" />
                Email Discovery & DNS/MX Check
              </div>
              <button
                type="button"
                onClick={handleRunVerify}
                disabled={verifying}
                className="px-3 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium disabled:opacity-60"
              >
                {verifying ? (
                  <span className="inline-flex items-center gap-1">
                    <Loader2 className="w-3 h-3 animate-spin" /> Checking MX...
                  </span>
                ) : (
                  "Check Domain MX"
                )}
              </button>
            </div>
            <div className="text-xs text-slate-600">
              Primary pattern:{" "}
              <code className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-800">
                {founder.email_pattern}
              </code>{" "}
              (masked preview: <span className="font-medium">{founder.masked_email}</span>)
            </div>

            {verifyError && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-1.5 text-[11px] text-rose-700">
                {verifyError}
              </div>
            )}

            {verifyInfo && (
              <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-1.5">
                <div className="flex items-center gap-1.5 font-medium text-slate-800">
                  <CheckCircle2
                    className={`w-3.5 h-3.5 ${
                      verifyInfo.mx_valid ? "text-emerald-700" : "text-amber-800"
                    }`}
                  />
                  Domain MX: {verifyInfo.mx_valid ? "Valid" : "Unverified"} ({verifyInfo.inferred_provider})
                  · SPF: {verifyInfo.has_spf ? "Yes" : "No"} · DMARC: {verifyInfo.has_dmarc ? "Yes" : "No"}
                </div>
                <div
                  className={`text-[11px] font-medium ${
                    verifyInfo.recipient_accepted ? "text-emerald-800" : "text-amber-800"
                  }`}
                >
                  Server Recipient Probe:{" "}
                  {verifyInfo.recipient_accepted
                    ? "Accepted at probe time (delivery not confirmed)"
                    : verifyInfo.catch_all_status === "probe_blocked"
                    ? "Port-25 probe blocked in host (DNS / saved benchmark only)"
                    : "Not confirmed (DNS / saved benchmark only)"}{" "}
                  — {verifyInfo.verification_scope}
                </div>
                <div className="text-slate-600">{verifyInfo.verification_note}</div>
                {verifyInfo.actionable_email && (
                  <div
                    className={`rounded border px-2.5 py-2 text-[11px] space-y-1 ${
                      verifyInfo.actionable_kind === "pattern_guess"
                        ? "bg-amber-50 border-amber-200"
                        : "bg-emerald-50 border-emerald-200"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span
                        className={`font-semibold ${
                          verifyInfo.actionable_kind === "pattern_guess"
                            ? "text-amber-950"
                            : "text-emerald-950"
                        }`}
                      >
                        {verifyInfo.actionable_kind === "pattern_guess"
                          ? "Pattern-Based Guess:"
                          : "Publicly Disclosed Contact:"}{" "}
                        <code
                          className={`select-all bg-white px-1.5 py-0.5 rounded border break-all max-w-full ${
                            verifyInfo.actionable_kind === "pattern_guess"
                              ? "border-amber-200"
                              : "border-emerald-200"
                          }`}
                        >
                          {verifyInfo.actionable_email}
                        </code>
                      </span>
                      <button
                        type="button"
                        onClick={() => navigator.clipboard?.writeText(verifyInfo.actionable_email || "")}
                        className={`px-2 py-0.5 rounded bg-white border font-medium ${
                          verifyInfo.actionable_kind === "pattern_guess"
                            ? "border-amber-200 text-amber-900 hover:bg-amber-100"
                            : "border-emerald-200 text-emerald-800 hover:bg-emerald-100"
                        }`}
                      >
                        Copy
                      </button>
                    </div>
                    <div
                      className={
                        verifyInfo.actionable_kind === "pattern_guess"
                          ? "text-amber-900"
                          : "text-emerald-800"
                      }
                    >
                      {verifyInfo.actionable_status}
                    </div>
                  </div>
                )}
                {verifyInfo.live_discoveries && verifyInfo.live_discoveries.length > 0 && (
                  <div className="rounded bg-emerald-50/70 border border-emerald-200 px-2.5 py-2 space-y-1 text-[11px]">
                    <div className="font-semibold text-emerald-900">
                      Live OSS Discovery ({verifyInfo.discovery_status}):
                    </div>
                    {verifyInfo.live_discoveries.slice(0, 2).map((hit, idx) => (
                      <div key={idx} className="text-slate-700">
                        <span className="font-medium">{hit.source_kind}</span>:{" "}
                        <code className="select-all">{hit.disclosed_email || hit.masked_email}</code> ({hit.candidate_pattern}) —{" "}
                        <span className="font-medium text-emerald-800">
                          {hit.deliverability_label || hit.evidence_tier}
                        </span>{" "}
                        <a href={hit.source_url} target="_blank" rel="noreferrer" className="text-[#0A45FF] underline">
                          source ↗
                        </a>
                      </div>
                    ))}
                  </div>
                )}
                {verifyInfo.oss_research_note && (
                  <div className="text-[#1D4ED8] bg-[#EEF3FF]/60 border border-[#DBE6FE] rounded px-2.5 py-1.5 text-[11px]">
                    {verifyInfo.oss_research_note}
                  </div>
                )}
                {verifyInfo.public_contacts.length > 0 && (
                  <div className="text-slate-600">
                    Public site contacts found: {verifyInfo.public_contacts.join(", ")}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Clickable Public Sources & Per-Field Citations (inside scrollable body) */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-2 text-[11px] text-slate-600">
            <div className="font-semibold text-slate-700">
              Sources & Audit ({startup.last_checked || "—"} · {startup.last_verified || "URL check"})
            </div>
            <div>{startup.source_notes}</div>
            {startup.source_urls?.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {startup.source_urls.map((url) => (
                  <a
                    key={url}
                    href={url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-[#0A45FF] hover:underline truncate max-w-full sm:max-w-[200px]"
                  >
                    {url.replace(/^https?:\/\/(www\.)?/, "")}
                  </a>
                ))}
              </div>
            )}
            {startup.field_sources && Object.keys(startup.field_sources).length > 0 && (
              <div className="pt-1.5 border-t border-slate-100 space-y-1 text-[11px]">
                <div className="font-semibold text-slate-700">Per-Field Citations:</div>
                {Object.entries(startup.field_sources).map(([field, urls]) => {
                  const statusInfo = fieldCheckStatusLabel(startup.field_checks?.[field]);
                  return (
                    <div key={field} className="flex flex-wrap items-center gap-1.5">
                      <span className="font-medium text-slate-700">{field}:</span>
                      <span
                        className={`px-1.5 py-0.2 rounded text-[10px] font-medium ${
                          statusInfo.matched
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {statusInfo.text}
                      </span>
                      {urls.map((u) => (
                        <a
                          key={u}
                          href={u}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#0A45FF] hover:underline truncate max-w-full sm:max-w-[200px]"
                        >
                          {u.replace(/^https?:\/\/(www\.)?/, "")}
                        </a>
                      ))}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Compact Footer CTA */}
        <div className="px-4 sm:px-6 py-3.5 border-t border-slate-100 bg-slate-50/70 space-y-2">
          {draftError && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-1.5 text-[11px] text-rose-700">
              {draftError}
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-600 min-w-0">
              <span className="truncate max-w-full sm:max-w-[230px]">
                {citation.hasFieldSources
                  ? `${citation.matchedCount}/${citation.mappedCount} field checks in Sources & Audit`
                  : "URL reachability check only"}
              </span>
              {ollamaReachable ? (
                <label className="inline-flex items-center gap-1 text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useOllama}
                    onChange={(e) => onToggleOllama(e.target.checked)}
                  />
                  Ollama ({ollamaModel} · experimental)
                </label>
              ) : (
                <span className="text-slate-600">· Template mode (deterministic grounded-nlg · no live LLM)</span>
              )}
            </div>
            <button
              type="button"
              onClick={handleDraft}
              disabled={drafting}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium shadow-sm disabled:opacity-60"
            >
              {drafting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Mail className="w-3.5 h-3.5" />}
              {ollamaReachable && useOllama ? "Generate Ollama Draft (Experimental)" : "Generate Template Draft"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
