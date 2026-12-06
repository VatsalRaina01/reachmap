import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Copy,
  FileText,
  GraduationCap,
  Loader2,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "../api";
import type { EmailAngle, EmailDraft, MatchedStartup, OutreachItem } from "../types";
import { recentFocusLabel } from "../utils/citations";

interface MessagesViewProps {
  profileId: string;
  ollamaReachable: boolean;
  ollamaModel?: string;
  useOllama: boolean;
  onToggleOllama: (val: boolean) => void;
  smtpSelfEnabled: boolean;
  publicDemoMode: boolean;
  selectedDraftId: string | null;
  drafts: EmailDraft[];
  outreach: OutreachItem[];
  matches: MatchedStartup[];
  onRefreshData: () => Promise<void>;
  onGoToPeople: () => void;
  onGoToTracker: () => void;
}

function BodyWithHookPreview({ body, hookSentence }: { body: string; hookSentence: string }) {
  if (!hookSentence || !body.includes(hookSentence)) {
    return <p className="whitespace-pre-wrap text-sm text-slate-700 leading-relaxed">{body}</p>;
  }
  const idx = body.indexOf(hookSentence);
  const before = body.slice(0, idx);
  const after = body.slice(idx + hookSentence.length);
  return (
    <p className="whitespace-pre-wrap text-sm text-slate-700 leading-relaxed">
      {before}
      <span className="mapped-underline text-slate-900 font-medium">{hookSentence}</span>
      {after}
    </p>
  );
}

export function MessagesView({
  profileId,
  ollamaReachable,
  ollamaModel = "mistral:latest",
  useOllama,
  onToggleOllama,
  smtpSelfEnabled,
  publicDemoMode,
  selectedDraftId,
  drafts,
  outreach,
  matches,
  onRefreshData,
  onGoToPeople,
  onGoToTracker,
}: MessagesViewProps) {
  const [subTab, setSubTab] = useState<"drafts" | "outbox">("drafts");
  const activeDrafts = useMemo(
    () => drafts.filter((d) => d.status === "drafted"),
    [drafts]
  );
  const [idx, setIdx] = useState(0);
  const currentDraft = activeDrafts[idx] || activeDrafts[0] || null;

  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [angle, setAngle] = useState<EmailAngle>("founder_chat");
  const [previewHighlighted, setPreviewHighlighted] = useState(true);
  const [saving, setSaving] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [showSendModal, setShowSendModal] = useState(false);
  const [sendMode, setSendMode] = useState<"simulated" | "smtp_self">("simulated");
  const [testRecipient, setTestRecipient] = useState("");
  const [sending, setSending] = useState(false);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (selectedDraftId) {
      const targetIdx = activeDrafts.findIndex((d) => d.id === selectedDraftId);
      if (targetIdx >= 0) {
        setIdx(targetIdx);
        return;
      }
    }
    if (idx >= activeDrafts.length && activeDrafts.length > 0) {
      setIdx(0);
    }
  }, [activeDrafts, selectedDraftId, idx]);

  useEffect(() => {
    if (currentDraft) {
      setSubject(currentDraft.subject);
      setBody(currentDraft.body);
      setAngle(currentDraft.angle);
      setError("");
    }
  }, [currentDraft?.id, currentDraft?.updated_at]);

  const currentMatch = useMemo(
    () => (currentDraft ? matches.find((m) => m.startup.id === currentDraft.startup_id) : undefined),
    [matches, currentDraft]
  );

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3200);
  };

  const handleSaveEdit = async () => {
    if (!currentDraft) return;
    setSaving(true);
    setError("");
    try {
      await api.updateDraft(currentDraft.id, { subject, body, angle });
      await onRefreshData();
      showToast("Draft saved & grounding re-verified.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save draft.");
    } finally {
      setSaving(false);
    }
  };

  const handleRegenerate = async (nextAngle?: EmailAngle) => {
    if (!currentDraft) return;
    const chosenAngle = nextAngle || angle;
    setRegenerating(true);
    setError("");
    try {
      await api.generateDrafts({
        profile_id: profileId,
        startup_ids: [currentDraft.startup_id],
        angle: chosenAngle,
        use_ollama: useOllama && ollamaReachable,
      });
      await onRefreshData();
      showToast(`Regenerated (${chosenAngle.replace("_", " ")}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regeneration failed.");
    } finally {
      setRegenerating(false);
    }
  };

  const handleDelete = async () => {
    if (!currentDraft) return;
    setError("");
    try {
      await api.deleteDraft(currentDraft.id);
      await onRefreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete draft.");
    }
  };

  const handleSendTest = async () => {
    if (!currentDraft) return;
    setSending(true);
    setError("");
    try {
      // Save any local edits first
      await api.updateDraft(currentDraft.id, { subject, body, angle });
      await api.sendTestEmail({
        draft_id: currentDraft.id,
        test_recipient_email: testRecipient,
        mode: sendMode,
      });
      await onRefreshData();
      setShowSendModal(false);
      showToast(
        sendMode === "simulated"
          ? "Logged to Outbox & Outreach Tracker (safe test mode)."
          : `Test email sent to ${testRecipient}!`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test send failed.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="min-h-full bg-[#FAFBFD] flex flex-col">
      {/* Top Header */}
      <div className="bg-white border-b border-slate-200/80 px-4 sm:px-6 py-4 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className="font-serif text-2xl font-medium text-slate-900">Messages</h1>
          <p className="text-xs text-slate-600 mt-0.5">
            Review CV-grounded personalization before safe test sending
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 shrink-0">
          <button
            onClick={() => setSubTab("drafts")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              subTab === "drafts"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-800"
            }`}
          >
            Drafts ({activeDrafts.length})
          </button>
          <button
            onClick={() => setSubTab("outbox")}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              subTab === "outbox"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-800"
            }`}
          >
            Outbox ({outreach.length})
          </button>
        </div>
      </div>

      {toast && (
        <div className="mx-6 mt-4 rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2 text-xs text-emerald-800 font-medium">
          {toast}
        </div>
      )}

      {subTab === "outbox" ? (
        <div className="p-3.5 sm:p-6 max-w-5xl mx-auto w-full space-y-3 min-w-0">
          {outreach.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-10 text-center space-y-2">
              <p className="text-sm text-slate-600">No test emails sent yet.</p>
              <p className="text-xs text-slate-600">
                Review any draft in Drafts and click "Test send" to preview delivery safely.
              </p>
            </div>
          ) : (
            outreach.map((item) => (
              <div
                key={item.id}
                className="bg-white rounded-2xl border border-slate-200 p-4 sm:p-5 space-y-2 min-w-0"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="font-medium text-slate-900 text-sm break-words">
                      {item.founder_name} · {item.company}
                    </div>
                    <div className="text-xs text-slate-600 break-all">
                      To: {item.recipient_display} · Channel: {item.channel}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] text-xs font-medium">
                      {item.status.replace("_", " ")}
                    </span>
                    <button
                      onClick={onGoToTracker}
                      className="text-xs text-[#0A45FF] font-medium hover:underline"
                    >
                      Open in Tracker →
                    </button>
                  </div>
                </div>
                <div className="text-xs font-medium text-slate-800">{item.subject}</div>
                <p className="text-xs text-slate-600 whitespace-pre-wrap bg-slate-50 rounded-xl p-3 border border-slate-100">
                  {item.body}
                </p>
              </div>
            ))
          )}
        </div>
      ) : !currentDraft ? (
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center max-w-md space-y-3">
            <Sparkles className="w-7 h-7 text-[#0A45FF] mx-auto" />
            <h2 className="font-serif text-2xl font-medium text-slate-900">
              No drafts waiting for review
            </h2>
            <p className="text-xs text-slate-600">
              Select 1 or more Indian startup founders in People to generate personalized cold
              outreach drafts.
            </p>
            <button
              onClick={onGoToPeople}
              className="px-4 py-2 rounded-xl bg-[#0A45FF] text-white text-xs font-medium"
            >
              Browse Ranked Founders
            </button>
          </div>
        </div>
      ) : (
        /* Split-Pane Mapped Email Studio */
        <div className="flex-1 p-3.5 sm:p-6 max-w-7xl mx-auto w-full min-w-0 grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Left: Email Editor */}
          <div className="lg:col-span-7 min-w-0 bg-white rounded-2xl border border-slate-200/90 shadow-xs flex flex-col">
            {/* Recipient & Grounding Header */}
            <div className="px-4 sm:px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-xs min-w-0">
                <span className="text-slate-600">To</span>
                <span className="inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 text-slate-800 font-medium max-w-full">
                  {currentDraft.founder_name}
                  <span className="text-slate-600 break-all">({currentDraft.masked_recipient})</span>
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {currentDraft.grounding.status === "checks_passed" ? (
                  <span
                    title={`${currentDraft.grounding.notes} ${currentDraft.grounding.scope_note}`}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[11px] font-medium"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {currentDraft.grounding.check_label || "Token & Metric Check Passed"}
                  </span>
                ) : (
                  <span
                    title={`${currentDraft.grounding.notes} ${currentDraft.grounding.scope_note}`}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-[11px] font-medium"
                  >
                    <AlertTriangle className="w-3.5 h-3.5" />
                    Token/Metric warning:{" "}
                    {[
                      ...currentDraft.grounding.unverified_claims,
                      ...currentDraft.grounding.unverified_metrics,
                    ].join(", ")}
                  </span>
                )}
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                    currentDraft.generator_mode.startsWith("ollama")
                      ? "bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE]"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {currentDraft.generator_mode.startsWith("ollama")
                    ? `Local LLM (${currentDraft.generator_mode})`
                    : `Deterministic Template (${currentDraft.generator_mode})`}
                </span>
              </div>
            </div>
            {currentDraft.grounding.ollama_attempted &&
              currentDraft.grounding.fallback_reason && (
                <div className="px-5 py-2 bg-amber-50 border-b border-amber-200/80 text-[11px] text-amber-900">
                  <strong>Ollama fallback telemetry:</strong> experimental Ollama attempt did not
                  succeed (<code>{currentDraft.grounding.fallback_reason}</code>) — served
                  deterministic <code>grounded-nlg</code> template instead.
                </div>
              )}

            {/* Subject Row */}
            <div className="px-4 sm:px-5 py-3 border-b border-slate-100 flex flex-wrap items-center gap-2 sm:gap-3">
              <label htmlFor="draft-subject-input" className="text-xs text-slate-600 shrink-0">
                Subject
              </label>
              <input
                id="draft-subject-input"
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="flex-1 min-w-[90px] w-full sm:w-auto text-sm font-medium text-slate-900 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => handleRegenerate()}
                disabled={regenerating}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 hover:border-[#0A45FF] text-xs font-medium text-slate-700 disabled:opacity-60 shrink-0"
              >
                {regenerating ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="w-3.5 h-3.5" />
                )}
                Regenerate
              </button>
            </div>

            {/* Angle + Highlight Toggle Bar */}
            <div className="px-4 sm:px-5 py-2.5 bg-slate-50/70 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-slate-600">Angle:</span>
                {(
                  [
                    ["founder_chat", "15-min Chat"],
                    ["builder_note", "Builder Note"],
                    ["role_pitch", "Role Pitch"],
                  ] as [EmailAngle, string][]
                ).map(([val, label]) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => {
                      setAngle(val);
                      handleRegenerate(val);
                    }}
                    className={`px-2.5 py-1 rounded-lg font-medium transition-colors ${
                      angle === val
                        ? "bg-[#EEF3FF] text-[#0A45FF] border border-[#DBE6FE]"
                        : "text-slate-600 hover:bg-slate-200/60"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-3">
                {ollamaReachable ? (
                  <label
                    className="inline-flex items-center gap-1.5 text-[11px] text-slate-700 cursor-pointer"
                    title="Experimental: /api/tags endpoint responded, but slow CPU generation or failed grounding checks fall back to deterministic grounded-nlg."
                  >
                    <input
                      type="checkbox"
                      checked={useOllama}
                      onChange={(e) => onToggleOllama(e.target.checked)}
                    />
                    Local Ollama ({ollamaModel} · experimental)
                  </label>
                ) : (
                  <span
                    title="Ollama service not detected locally; using deterministic template composition."
                    className="text-[11px] text-slate-600"
                  >
                    Template mode (Ollama unreachable)
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => setPreviewHighlighted((v) => !v)}
                  className="text-[11px] font-medium text-[#0A45FF] hover:underline"
                >
                  {previewHighlighted ? "Switch to Raw Edit Mode" : "Show Highlighted Hook Preview"}
                </button>
              </div>
            </div>

            {/* Body Editor or Highlighted Preview */}
            <div className="p-4 sm:p-5 space-y-4">
              {previewHighlighted ? (
                <div
                  onClick={() => setPreviewHighlighted(false)}
                  title="Click to edit email body"
                  className="min-h-[240px] cursor-text rounded-xl border border-transparent hover:border-slate-200 p-2 transition-colors"
                >
                  <BodyWithHookPreview
                    body={body}
                    hookSentence={currentDraft.grounding.hook_sentence}
                  />
                  <div className="mt-4 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
                    <span>
                      Blue-underlined sentence is derived from detected overlap tags and static
                      startup fields (review wording before sending).
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setPreviewHighlighted(false);
                      }}
                      className="font-medium text-[#0A45FF] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] rounded"
                    >
                      Edit email body
                    </button>
                  </div>
                </div>
              ) : (
                <textarea
                  aria-label="Email body"
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  rows={11}
                  className="w-full rounded-xl border border-slate-200 p-3.5 text-sm text-slate-800 leading-relaxed focus:outline-none focus:ring-2 focus:ring-[#0A45FF]/15 focus:border-[#0A45FF]"
                />
              )}

              {/* Grounding Details + Delivery Scope */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg border border-slate-200 bg-slate-50 text-[11px] text-slate-600">
                  <span>Text-only draft (no resume file attached)</span>
                </div>

                <div className="text-[11px] text-slate-600">
                  Checked:{" "}
                  <span className="font-medium text-slate-700">
                    {[
                      ...currentDraft.grounding.verified_claims.slice(0, 4),
                      ...currentDraft.grounding.checked_metrics.slice(0, 2),
                    ].join(", ") || "Name & startup"}
                  </span>
                </div>
              </div>
              <div className="text-[11px] text-slate-600">{currentDraft.grounding.scope_note}</div>

              {(currentDraft.grounding.facts_used?.length ||
                currentDraft.grounding.citations_used?.length ||
                currentDraft.grounding.qualitative_caution) && (
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3 space-y-1.5 text-[11px]">
                  <div className="font-semibold text-slate-700">
                    Startup / Founder Facts & Citations Referenced
                  </div>
                  {(currentDraft.grounding.claim_provenance?.length ||
                    currentDraft.grounding.facts_used?.length) && (
                    <ul className="space-y-1 text-slate-600">
                      {currentDraft.grounding.claim_provenance &&
                      currentDraft.grounding.claim_provenance.length > 0
                        ? currentDraft.grounding.claim_provenance.map((row, i) => {
                            const ok =
                              row.status === "html_tokens_screened" ||
                              row.status === "html_keywords_matched" ||
                              row.status === "content_matched";
                            return (
                              <li key={i} className="flex flex-wrap items-center gap-1.5">
                                <span
                                  className={`px-1.5 py-0.2 rounded text-[10px] font-medium shrink-0 ${
                                    ok
                                      ? "bg-emerald-50 text-emerald-700"
                                      : "bg-amber-50 text-amber-800 border border-amber-200"
                                  }`}
                                >
                                  {row.status_label}
                                </span>
                                <span>{row.claim}</span>
                                {row.url && (
                                  <a
                                    href={row.url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="text-[#0A45FF] hover:underline truncate max-w-[180px]"
                                  >
                                    ({row.url.replace(/^https?:\/\/(www\.)?/, "")})
                                  </a>
                                )}
                              </li>
                            );
                          })
                        : currentDraft.grounding.facts_used?.map((f, i) => <li key={i}>{f}</li>)}
                    </ul>
                  )}
                  {currentDraft.grounding.citations_used &&
                  currentDraft.grounding.citations_used.length > 0 ? (
                    <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                      <span className="text-slate-600">Cited URLs:</span>
                      {currentDraft.grounding.citations_used.map((u) => (
                        <a
                          key={u}
                          href={u}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#0A45FF] hover:underline truncate max-w-[220px]"
                        >
                          {u.replace(/^https?:\/\/(www\.)?/, "")}
                        </a>
                      ))}
                    </div>
                  ) : (
                    <div className="text-amber-800">
                      No per-field citations linked for this startup (URL check only).
                    </div>
                  )}
                  {currentDraft.grounding.qualitative_caution && (
                    <div className="text-amber-800 bg-amber-50/70 border border-amber-200/80 rounded-lg px-2.5 py-1.5">
                      {currentDraft.grounding.qualitative_caution}
                    </div>
                  )}
                </div>
              )}

              {error && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
                  {error}
                </div>
              )}
            </div>

            {/* Bottom Controls */}
            <div className="px-4 sm:px-5 py-3.5 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 sm:gap-3">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleSaveEdit}
                  disabled={saving}
                  className="px-3 py-1.5 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-medium text-slate-700"
                >
                  {saving ? "Saving..." : "Save & Re-Verify"}
                </button>
                <button
                  type="button"
                  aria-label="Copy email"
                  onClick={() => {
                    navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
                    showToast("Copied email to clipboard.");
                  }}
                  className="p-2 rounded-xl border border-slate-200 text-slate-600 hover:text-slate-900"
                  title="Copy email"
                >
                  <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label="Delete draft"
                  onClick={handleDelete}
                  className="p-2 rounded-xl border border-slate-200 text-slate-600 hover:text-rose-600"
                  title="Delete draft"
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </div>

              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-600 mr-1 tabular-nums">
                  {idx + 1} / {activeDrafts.length}
                </span>
                <button
                  type="button"
                  aria-label="Previous draft"
                  disabled={idx === 0}
                  onClick={() => setIdx((i) => Math.max(0, i - 1))}
                  className="p-1.5 rounded-lg border border-slate-200 text-slate-600 disabled:opacity-35"
                >
                  <ChevronLeft className="w-4 h-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label="Next draft"
                  disabled={idx >= activeDrafts.length - 1}
                  onClick={() => setIdx((i) => Math.min(activeDrafts.length - 1, i + 1))}
                  className="p-1.5 rounded-lg border border-slate-200 text-slate-600 disabled:opacity-35"
                >
                  <ChevronRight className="w-4 h-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => setShowSendModal(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium shadow-sm ml-1"
                >
                  <Send className="w-3.5 h-3.5" />
                  Test Send
                </button>
              </div>
            </div>
          </div>

          {/* Right: Inline Founder & Startup Context Panel (Mapped signature) */}
          <div className="lg:col-span-5 min-w-0 bg-white rounded-2xl border border-slate-200/90 shadow-xs p-4 sm:p-5 space-y-5">
            {currentMatch ? (
              <>
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md" title={currentMatch.score_note}>
                      Rank #{currentMatch.rank} · Pool Index {currentMatch.match_score}/100 (relative)
                    </span>
                    <span className="text-xs text-slate-600">{currentMatch.startup.stage}</span>
                  </div>
                  <h2 className="font-serif text-2xl font-medium text-slate-900 mt-2">
                    {currentMatch.startup.founder.name}
                  </h2>
                  <p className="text-xs text-slate-600">
                    {currentMatch.startup.founder.role} at{" "}
                    <span className="font-semibold text-slate-900">
                      {currentMatch.startup.company}
                    </span>{" "}
                    · {currentMatch.startup.hq_city}
                  </p>
                  <div className="flex flex-wrap gap-1.5 mt-2.5">
                    {currentMatch.connection_pills.map((p) => (
                      <span
                        key={p}
                        className="px-2.5 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE] text-[11px] font-medium"
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="border-t border-slate-100 pt-4 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" />
                    Startup Context
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">
                    {currentMatch.startup.one_liner}
                  </p>
                  <div className="text-xs text-slate-600 rounded-lg bg-slate-50 border border-slate-100 p-2.5">
                    <span
                      className={`font-medium ${
                        recentFocusLabel(currentMatch.startup).matched
                          ? "text-slate-700"
                          : "text-amber-800"
                      }`}
                    >
                      {recentFocusLabel(currentMatch.startup).label}
                    </span>
                    {currentMatch.startup.recent_hook}
                  </div>
                </div>

                <div className="border-t border-slate-100 pt-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                      Experience
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-medium">
                      Unverified bio note · omitted from ranking & drafts
                    </span>
                  </div>
                  {currentMatch.startup.founder.experience_timeline.map((exp, i) => (
                    <div key={i} className="flex items-start gap-2.5 text-xs">
                      <div className="w-7 h-7 rounded-lg bg-slate-100 flex items-center justify-center shrink-0">
                        <Building2 className="w-3.5 h-3.5 text-slate-600" />
                      </div>
                      <div>
                        <div className="font-medium text-slate-900">{exp.title}</div>
                        <div className="text-slate-600">{exp.org}</div>
                        <div className="text-slate-600">
                          {exp.period} · {exp.location}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="border-t border-slate-100 pt-4 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                    Education
                  </div>
                  <div className="flex items-start gap-2.5 text-xs">
                    <div className="w-7 h-7 rounded-lg bg-slate-100 flex items-center justify-center shrink-0">
                      <GraduationCap className="w-3.5 h-3.5 text-slate-600" />
                    </div>
                    <div className="text-slate-700">{currentMatch.startup.founder.education}</div>
                  </div>
                </div>
              </>
            ) : null}
          </div>
        </div>
      )}

      {/* Safe Test-Send Modal */}
      {showSendModal && currentDraft && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-[#EEF3FF] text-[#0A45FF] flex items-center justify-center shrink-0">
                <ShieldAlert className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-serif text-xl font-medium text-slate-900">
                  Safe Test Send Only
                </h3>
                <p className="text-xs text-slate-600 mt-0.5">
                  Per assignment rules, real startup founder domains are strictly blocked. Test-send
                  to yourself or log in the Simulated Outbox.
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <button
                type="button"
                onClick={() => setSendMode("simulated")}
                className={`p-3 rounded-xl border text-left transition-colors ${
                  sendMode === "simulated"
                    ? "border-[#0A45FF] bg-[#EEF3FF]/60 text-slate-900"
                    : "border-slate-200 text-slate-600"
                }`}
              >
                <div className="font-semibold">Simulated Outbox</div>
                <div className="text-[11px] text-slate-600 mt-0.5">
                  Zero credentials · logs .eml + updates Tracker
                </div>
              </button>
              <button
                type="button"
                disabled={!smtpSelfEnabled}
                onClick={() => smtpSelfEnabled && setSendMode("smtp_self")}
                className={`p-3 rounded-xl border text-left transition-colors ${
                  !smtpSelfEnabled
                    ? "border-slate-200 bg-slate-50 text-slate-600 cursor-not-allowed opacity-70"
                    : sendMode === "smtp_self"
                    ? "border-[#0A45FF] bg-[#EEF3FF]/60 text-slate-900"
                    : "border-slate-200 text-slate-600"
                }`}
              >
                <div className="font-semibold">SMTP Test to Self</div>
                <div className="text-[11px] text-slate-600 mt-0.5">
                  {smtpSelfEnabled
                    ? "Sends only to server-allowlisted address"
                    : publicDemoMode
                    ? "Disabled in public demo"
                    : "Requires server SMTP_* & allowlist env"}
                </div>
              </button>
            </div>

            <div>
              <label htmlFor="test-recipient-input" className="block text-xs font-medium text-slate-700 mb-1">
                {sendMode === "simulated"
                  ? "Optional label / your test email"
                  : "Allowlisted personal test email (required)"}
              </label>
              <input
                id="test-recipient-input"
                type="email"
                value={testRecipient}
                onChange={(e) => setTestRecipient(e.target.value)}
                placeholder="you@gmail.com"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:outline-none focus:border-[#0A45FF]"
              />
            </div>

            {sendMode === "smtp_self" && smtpSelfEnabled && (
              <div className="text-xs bg-slate-50 p-3 rounded-xl border border-slate-200 text-slate-600">
                Uses server-side <code>SMTP_HOST</code> and enforces{" "}
                <code>TEST_RECIPIENT_ALLOWLIST</code> (no arbitrary SMTP hosts accepted from client).
              </div>
            )}

            {error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowSendModal(false)}
                className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-medium text-slate-600"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSendTest}
                disabled={sending}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium disabled:opacity-60"
              >
                {sending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                {sendMode === "simulated" ? "Confirm Test Log" : "Send to Myself"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
