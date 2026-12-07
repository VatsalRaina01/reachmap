import { useEffect, useMemo, useState } from "react";
import {
  Bookmark,
  Building2,
  Check,
  ExternalLink,
  GraduationCap,
  LayoutList,
  Loader2,
  Mail,
  PanelLeft,
  Search,
  Sparkles,
} from "lucide-react";
import type { DataScopeStats, EmailAngle, MatchedStartup } from "../types";
import { fieldCheckStatusLabel, recentFocusLabel, summarizeCitations } from "../utils/citations";

interface PeopleViewProps {
  matches: MatchedStartup[];
  loading: boolean;
  savedOnly: boolean;
  draftsCount: number;
  dataScope?: DataScopeStats;
  ollamaReachable: boolean;
  ollamaModel: string;
  useOllama: boolean;
  onToggleOllama: (val: boolean) => void;
  onInspectStartup: (match: MatchedStartup) => void;
  onToggleSave: (startupId: string) => void;
  onGenerateDrafts: (
    startupIds: string[],
    angle: EmailAngle,
    useOllamaOverride?: boolean
  ) => Promise<void>;
  onViewDrafts: () => void;
}

export function PeopleView({
  matches,
  loading,
  savedOnly,
  draftsCount,
  dataScope,
  ollamaReachable,
  ollamaModel,
  useOllama,
  onToggleOllama,
  onInspectStartup,
  onToggleSave,
  onGenerateDrafts,
  onViewDrafts,
}: PeopleViewProps) {
  const [viewMode, setViewMode] = useState<"table" | "dossier">("table");
  const [search, setSearch] = useState("");
  const [cityFilter, setCityFilter] = useState("all");
  const [stageFilter, setStageFilter] = useState("all");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [activeDossierId, setActiveDossierId] = useState<string | null>(null);
  const [angle, setAngle] = useState<EmailAngle>("founder_chat");
  const [generating, setGenerating] = useState(false);
  const [actionError, setActionError] = useState("");

  const cities = useMemo(
    () => ["all", ...Array.from(new Set(matches.map((m) => m.startup.hq_city))).sort()],
    [matches]
  );
  const stages = useMemo(
    () => ["all", ...Array.from(new Set(matches.map((m) => m.startup.stage))).sort()],
    [matches]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return matches.filter((m) => {
      if (savedOnly && !m.saved) return false;
      if (remoteOnly && !m.startup.remote_friendly) return false;
      if (cityFilter !== "all" && m.startup.hq_city !== cityFilter) return false;
      if (stageFilter !== "all" && m.startup.stage !== stageFilter) return false;
      if (!q) return true;
      const hay = `${m.startup.founder.name} ${m.startup.company} ${m.startup.sector} ${m.startup.hq_city} ${m.startup.tech_stack.join(" ")} ${m.connection_pills.join(" ")}`.toLowerCase();
      return hay.includes(q);
    });
  }, [matches, savedOnly, remoteOnly, cityFilter, stageFilter, search]);

  useEffect(() => {
    if (filtered.length > 0 && (!activeDossierId || !filtered.some((m) => m.startup.id === activeDossierId))) {
      setActiveDossierId(filtered[0].startup.id);
    }
  }, [filtered, activeDossierId]);

  const activeDossier = useMemo(
    () => filtered.find((m) => m.startup.id === activeDossierId) || filtered[0] || null,
    [filtered, activeDossierId]
  );

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleQuickStartTop5 = async () => {
    const top5 = filtered.slice(0, 5).map((m) => m.startup.id);
    if (top5.length === 0) return;
    setGenerating(true);
    setActionError("");
    try {
      await onGenerateDrafts(top5, angle, useOllama);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not generate drafts.");
    } finally {
      setGenerating(false);
    }
  };

  const handleGenerate = async () => {
    if (selectedIds.length === 0) return;
    setGenerating(true);
    setActionError("");
    try {
      await onGenerateDrafts(selectedIds, angle, useOllama);
      setSelectedIds([]);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not generate drafts.");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="min-h-full bg-[#FAFBFD] pb-24">
      {/* Top Bar (with Table | Dossier toggle matching mpped.com) */}
      <div className="bg-white border-b border-slate-200/80 px-4 sm:px-6 py-4 space-y-3">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="font-serif text-2xl font-medium text-slate-900">
              {savedOnly ? "Saved Founders" : "People"}
            </h1>
            <p className="text-xs text-slate-600 mt-0.5">
              {filtered.length} curated Indian startup founders · internal prototype ranker (Pool
              56–97; self-authored diagnostic only — no independent human validation yet) ·{" "}
              {dataScope
                ? `${dataScope.all_four_fields_screened}/${dataScope.total_startups} full 4/4 automated HTML-screened (keyword co-occurrence ≠ human verification)`
                : "HTML-screened citations shown per row"}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Table | Dossier Switcher */}
            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 shrink-0">
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  viewMode === "table"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-800"
                }`}
              >
                <LayoutList className="w-3.5 h-3.5" />
                Table
              </button>
              <button
                type="button"
                onClick={() => setViewMode("dossier")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  viewMode === "dossier"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-800"
                }`}
              >
                <PanelLeft className="w-3.5 h-3.5" />
                Dossier
              </button>
            </div>

            <button
              onClick={onViewDrafts}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:border-[#0A45FF] text-xs font-medium text-slate-800 whitespace-nowrap shrink-0"
            >
              <Mail className="w-3.5 h-3.5 text-[#0A45FF]" />
              View all drafts ({draftsCount})
            </button>
          </div>
        </div>

        {/* Mapped-style "Suggested emails for today -> Start" banner */}
        {!savedOnly && filtered.length > 0 && (
          <div className="max-w-7xl mx-auto rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-slate-700">
              <span className="font-medium text-slate-900">
                Top {Math.min(5, filtered.length)} startup founder matches
              </span>{" "}
              suggested for today based on your CV & targeting answers.
            </span>
            <div className="flex items-center gap-3">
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
                <span className="text-[11px] text-slate-600">
                  Deterministic template mode (grounded-nlg · no live LLM)
                </span>
              )}
              <button
                type="button"
                onClick={handleQuickStartTop5}
                disabled={generating}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium disabled:opacity-60"
              >
                {generating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
                {ollamaReachable && useOllama ? "Start Ollama Drafts" : "Start Template Drafts"}
              </button>
            </div>
          </div>
        )}

        {actionError && (
          <div role="alert" className="max-w-7xl mx-auto rounded-xl bg-rose-50 border border-rose-200 px-4 py-2 text-xs text-rose-700">
            {actionError}
          </div>
        )}

        {/* Search & Filters */}
        <div className="max-w-7xl mx-auto flex flex-wrap items-center gap-2 text-xs">
          <div className="w-full sm:flex-1 sm:min-w-[240px] max-w-md relative">
            <Search className="w-3.5 h-3.5 text-slate-600 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              aria-label="Search ranked Indian startup founders"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Search through ${matches.length} ranked Indian startup founders...`}
              className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs focus:outline-none focus:border-[#0A45FF]"
            />
          </div>

          <select
            aria-label="Filter by Indian city"
            value={cityFilter}
            onChange={(e) => setCityFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-slate-700 focus:outline-none"
          >
            {cities.map((c) => (
              <option key={c} value={c}>
                {c === "all" ? "All Cities" : c}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by startup stage"
            value={stageFilter}
            onChange={(e) => setStageFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-slate-700 focus:outline-none"
          >
            {stages.map((st) => (
              <option key={st} value={st}>
                {st === "all" ? "All Stages" : st}
              </option>
            ))}
          </select>

          <label className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white cursor-pointer text-slate-700">
            <input
              type="checkbox"
              checked={remoteOnly}
              onChange={(e) => setRemoteOnly(e.target.checked)}
              className="rounded border-slate-300 text-[#0A45FF]"
            />
            Remote-friendly
          </label>
        </div>
      </div>

      {/* Main Content: Table OR Dossier Split View */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-5">
        {loading ? (
          <div className="bg-white rounded-2xl border border-slate-200 py-16 flex items-center justify-center gap-2 text-sm text-slate-600">
            <Loader2 className="w-4 h-4 animate-spin text-[#0A45FF]" />
            Ranking Indian startups...
          </div>
        ) : filtered.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 py-14 text-center text-sm text-slate-600">
            No startups match the active filters.
          </div>
        ) : viewMode === "dossier" && activeDossier ? (
          /* Mapped-style Dossier Split View */
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <div className="lg:col-span-5 min-w-0 bg-white rounded-2xl border border-slate-200/90 shadow-xs divide-y divide-slate-100 max-h-[72vh] overflow-y-auto">
              {filtered.map((m) => {
                const isActive = m.startup.id === activeDossier.startup.id;
                const initials = m.startup.founder.name
                  .split(" ")
                  .map((p) => p[0])
                  .slice(0, 2)
                  .join("");
                return (
                  <div
                    key={m.startup.id}
                    onClick={() => setActiveDossierId(m.startup.id)}
                    className={`p-3 sm:p-3.5 cursor-pointer flex items-center gap-2 sm:gap-3 transition-colors ${
                      isActive ? "bg-[#EEF3FF]/60" : "hover:bg-slate-50"
                    }`}
                  >
                    <span className="text-xs font-semibold text-slate-600 w-4 sm:w-5 tabular-nums">
                      {m.rank}
                    </span>
                    <button
                      type="button"
                      aria-label={`Select ${m.startup.founder.name} for outreach draft`}
                      aria-pressed={selectedIds.includes(m.startup.id)}
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleSelect(m.startup.id);
                      }}
                      className={`w-4 h-4 rounded border flex items-center justify-center shrink-0 ${
                        selectedIds.includes(m.startup.id)
                          ? "bg-[#0A45FF] border-[#0A45FF] text-white"
                          : "border-slate-300 bg-white"
                      }`}
                    >
                      {selectedIds.includes(m.startup.id) && (
                        <Check className="w-3 h-3 stroke-[3]" />
                      )}
                    </button>
                    <div className="hidden sm:flex w-8 h-8 rounded-full bg-slate-100 border border-slate-200 items-center justify-center text-xs font-semibold text-slate-700 shrink-0">
                      {initials}
                    </div>
                    <div className="min-w-0 flex-1">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setActiveDossierId(m.startup.id);
                        }}
                        className="text-sm font-semibold text-[#0A45FF] truncate max-w-full text-left block hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] rounded"
                      >
                        {m.startup.founder.name}
                      </button>
                      <div className="text-xs text-slate-600 truncate">
                        {m.startup.founder.role} at {m.startup.company}
                      </div>
                      <div className="text-[11px] text-slate-600 truncate mt-0.5">
                        {m.connection_pills.join(" · ")}
                      </div>
                    </div>
                    <span
                      className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[11px] font-semibold tabular-nums shrink-0"
                      title={m.score_note}
                    >
                      Pool <span className="hidden sm:inline">Index </span>
                      {m.match_score}
                    </span>
                  </div>
                );
              })}
            </div>

            {/* Right Inline Dossier Card */}
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200/90 shadow-xs p-4 sm:p-6 space-y-5 min-w-0">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                <div className="min-w-0 sm:flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs font-semibold text-slate-600">
                      Rank #{activeDossier.rank}
                    </span>
                    <span
                      className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-xs font-semibold"
                      title={activeDossier.score_note}
                    >
                      Pool Index {activeDossier.match_score}/100 (relative)
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-xs">
                      {activeDossier.startup.stage}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                        (() => {
                          const cit = summarizeCitations(activeDossier.startup);
                          return cit.tone === "blue"
                            ? "bg-[#EEF3FF] text-[#1D4ED8]"
                            : cit.tone === "amber"
                            ? "bg-amber-50 text-amber-800 border border-amber-200"
                            : "bg-slate-100 text-slate-600";
                        })()
                      }`}
                    >
                      {summarizeCitations(activeDossier.startup).badgeText}
                    </span>
                  </div>
                  <h2 className="font-serif text-3xl font-medium text-slate-900 mt-1.5">
                    {activeDossier.startup.founder.name}
                  </h2>
                  <p className="text-sm text-slate-600">
                    {activeDossier.startup.founder.role} at{" "}
                    <a
                      href={activeDossier.startup.website}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#0A45FF] font-medium hover:underline inline-flex items-center gap-1"
                    >
                      {activeDossier.startup.company}
                      <ExternalLink className="w-3 h-3" />
                    </a>{" "}
                    · {activeDossier.startup.hq_city}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    aria-label={
                      activeDossier.saved
                        ? `Remove ${activeDossier.startup.founder.name} from saved`
                        : `Save ${activeDossier.startup.founder.name}`
                    }
                    aria-pressed={activeDossier.saved}
                    title={activeDossier.saved ? "Remove from saved" : "Save founder"}
                    onClick={() => onToggleSave(activeDossier.startup.id)}
                    className={`p-2 rounded-xl border transition-colors ${
                      activeDossier.saved
                        ? "border-[#DBE6FE] bg-[#EEF3FF] text-[#0A45FF]"
                        : "border-slate-200 text-slate-600 hover:text-slate-800"
                    }`}
                  >
                    <Bookmark
                      className="w-4 h-4"
                      aria-hidden="true"
                      fill={activeDossier.saved ? "currentColor" : "none"}
                    />
                  </button>
                  <button
                    type="button"
                    onClick={() => onGenerateDrafts([activeDossier.startup.id], angle)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium shadow-sm"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    Draft Email
                  </button>
                </div>
              </div>

              {/* Shared Connections Box */}
              <div className="rounded-xl border border-[#DBE6FE] bg-[#EEF3FF]/45 p-3.5 space-y-1.5">
                <div className="flex flex-wrap gap-1.5">
                  {activeDossier.connection_pills.map((pill) => (
                    <span
                      key={pill}
                      className="px-2.5 py-0.5 rounded-full bg-white text-[#1D4ED8] border border-[#DBE6FE] text-xs font-medium"
                    >
                      {pill}
                    </span>
                  ))}
                </div>
                <p className="text-xs text-slate-600">{activeDossier.match_reason}</p>
              </div>

              {/* Prominent Evidence Callout & Startup Overview */}
              <div className="space-y-2">
                <div
                  className={`rounded-xl border px-3 py-2 text-[11px] ${
                    summarizeCitations(activeDossier.startup).tone === "blue"
                      ? "border-[#DBE6FE] bg-[#EEF3FF]/50 text-[#1D4ED8]"
                      : "border-amber-200 bg-amber-50/80 text-amber-900"
                  }`}
                >
                  {summarizeCitations(activeDossier.startup).evidenceBanner}
                </div>
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  About {activeDossier.startup.company}
                </div>
                <p className="text-sm text-slate-800">{activeDossier.startup.one_liner}</p>
                <p className="text-xs text-slate-600">
                  <span className="font-semibold text-slate-700">Why work here: </span>
                  {activeDossier.startup.why_work_here}
                </p>
                <div className="text-xs rounded-lg bg-slate-50 border border-slate-100 p-2.5 text-slate-600">
                  <span
                    className={`font-semibold ${
                      recentFocusLabel(activeDossier.startup).matched
                        ? "text-slate-800"
                        : "text-amber-800"
                    }`}
                  >
                    {recentFocusLabel(activeDossier.startup).label}
                  </span>
                  {activeDossier.startup.recent_hook}
                </div>
                {activeDossier.startup.source_urls?.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] text-slate-600">
                    <span>
                      Auto URL check: {activeDossier.startup.last_checked || "—"} · Status:{" "}
                      {activeDossier.startup.last_verified} · Links:
                    </span>
                    {activeDossier.startup.source_urls.map((url) => (
                      <a
                        key={url}
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#0A45FF] hover:underline truncate max-w-[220px]"
                      >
                        {url.replace(/^https?:\/\/(www\.)?/, "")}
                      </a>
                    ))}
                  </div>
                )}
                {activeDossier.startup.field_sources &&
                  Object.keys(activeDossier.startup.field_sources).length > 0 && (
                    <div className="pt-2 space-y-1 text-[11px] text-slate-600 bg-slate-50 rounded-lg p-2.5 border border-slate-100">
                      <div className="font-semibold text-slate-600">Per-Field Citations:</div>
                      {Object.entries(activeDossier.startup.field_sources).map(([field, urls]) => {
                        const statusInfo = fieldCheckStatusLabel(
                          activeDossier.startup.field_checks?.[field]
                        );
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
                                className="text-[#0A45FF] hover:underline truncate max-w-[200px]"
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

              {/* Experience Timeline */}
              <div className="border-t border-slate-100 pt-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                    Experience
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-medium">
                    Unverified bio note · omitted from ranking & drafts
                  </span>
                </div>
                {activeDossier.startup.founder.experience_timeline.map((exp, idx) => (
                  <div key={idx} className="flex items-start gap-3 text-xs">
                    <div className="w-8 h-8 rounded-lg bg-slate-100 border border-slate-200 flex items-center justify-center shrink-0">
                      <Building2 className="w-4 h-4 text-slate-600" />
                    </div>
                    <div>
                      <div className="font-semibold text-slate-900">{exp.title}</div>
                      <div className="text-slate-600">{exp.org}</div>
                      <div className="text-slate-600">
                        {exp.period} · {exp.location}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Education */}
              <div className="border-t border-slate-100 pt-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                    Education
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-medium">
                    Unverified bio summary · not ranked or drafted
                  </span>
                </div>
                <div className="flex items-start gap-3 text-xs">
                  <div className="w-8 h-8 rounded-lg bg-slate-100 border border-slate-200 flex items-center justify-center shrink-0">
                    <GraduationCap className="w-4 h-4 text-slate-600" />
                  </div>
                  <div>
                    <div className="font-medium text-slate-800">
                      {activeDossier.startup.founder.education}
                    </div>
                    <button
                      type="button"
                      onClick={() => onInspectStartup(activeDossier)}
                      className="text-[#0A45FF] hover:underline mt-1 text-xs font-medium"
                    >
                      Inspect Hybrid RRF Score & Domain MX →
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* Table View */
          <div className="bg-white rounded-2xl border border-slate-200/90 shadow-xs overflow-hidden min-w-0 max-w-full">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-600 bg-slate-50/50">
                    <th className="py-3 pl-4 pr-2 w-10"></th>
                    <th className="py-3 px-2 w-20">Rank</th>
                    <th className="py-3 px-3">Founder</th>
                    <th className="py-3 px-3">Startup</th>
                    <th className="py-3 px-3">Sector</th>
                    <th className="py-3 px-3">Stage</th>
                    <th className="py-3 px-3">Location</th>
                    <th className="py-3 px-3">Connection</th>
                    <th className="py-3 pr-4 pl-2 text-right w-14">Save</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-sm">
                  {filtered.map((m) => {
                    const checked = selectedIds.includes(m.startup.id);
                    const initials = m.startup.founder.name
                      .split(" ")
                      .map((p) => p[0])
                      .slice(0, 2)
                      .join("");

                    return (
                      <tr
                        key={m.startup.id}
                        className={`group transition-colors ${
                          checked ? "bg-[#EEF3FF]/45" : "hover:bg-slate-50/80"
                        }`}
                      >
                        <td className="py-3 pl-4 pr-2">
                          <button
                            type="button"
                            aria-label={`Select ${m.startup.founder.name} for outreach draft`}
                            aria-pressed={checked}
                            onClick={() => toggleSelect(m.startup.id)}
                            className={`w-4 h-4 rounded border flex items-center justify-center transition-colors ${
                              checked
                                ? "bg-[#0A45FF] border-[#0A45FF] text-white"
                                : "border-slate-300 bg-white hover:border-[#0A45FF]"
                            }`}
                          >
                            {checked && <Check className="w-3 h-3 stroke-[3]" />}
                          </button>
                        </td>

                        <td className="py-3 px-2">
                          <div className="flex items-center gap-1.5">
                            <span className="text-xs font-semibold text-slate-600 tabular-nums w-5">
                              {m.rank}
                            </span>
                            <span
                              title={m.score_note}
                              className="inline-flex items-center px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-[11px] font-semibold tabular-nums whitespace-nowrap"
                            >
                              Pool {m.match_score}
                            </span>
                          </div>
                        </td>

                        <td className="py-3 px-3">
                          <div className="flex items-center gap-2.5">
                            <div
                              aria-hidden="true"
                              className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-xs font-semibold text-slate-700 shrink-0"
                            >
                              {initials}
                            </div>
                            <div>
                              <button
                                type="button"
                                onClick={() => onInspectStartup(m)}
                                aria-label={`Inspect ${m.startup.founder.name} at ${m.startup.company}`}
                                className="font-medium text-[#0A45FF] group-hover:underline text-left rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF]"
                              >
                                {m.startup.founder.name}
                              </button>
                              <div className="text-xs text-slate-600">
                                {m.startup.founder.role} · {m.startup.founder.university_short}
                              </div>
                            </div>
                          </div>
                        </td>

                        <td className="py-3 px-3">
                          <button
                            type="button"
                            onClick={() => onInspectStartup(m)}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] rounded"
                          >
                            <div className="font-medium text-slate-900">{m.startup.company}</div>
                            <div className="flex items-center gap-1.5 mt-0.5">
                              <span className="text-xs text-slate-600">{m.startup.domain}</span>
                              <span
                                className={`px-1.5 py-0.2 rounded text-[10px] font-medium ${
                                  (() => {
                                    const cit = summarizeCitations(m.startup);
                                    return cit.tone === "blue"
                                      ? "bg-[#EEF3FF] text-[#1D4ED8]"
                                      : cit.tone === "amber"
                                      ? "bg-amber-50 text-amber-800"
                                      : "bg-slate-100 text-slate-600";
                                  })()
                                }`}
                              >
                                {summarizeCitations(m.startup).shortBadgeText}
                              </span>
                            </div>
                          </button>
                        </td>

                        <td className="py-3 px-3 text-xs text-slate-600 max-w-[180px]">
                          {m.startup.sector}
                        </td>

                        <td className="py-3 px-3">
                          <span className="inline-flex px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-xs font-medium">
                            {m.startup.stage}
                          </span>
                        </td>

                        <td className="py-3 px-3 text-xs text-slate-600">
                          <div>{m.startup.hq_city}</div>
                          {m.startup.remote_friendly && (
                            <span className="text-[10px] text-emerald-700 font-medium">
                              Remote OK
                            </span>
                          )}
                        </td>

                        <td
                          onClick={() => onInspectStartup(m)}
                          className="py-3 px-3 cursor-pointer"
                        >
                          <div className="flex flex-wrap gap-1">
                            {m.connection_pills.map((pill) => (
                              <span
                                key={pill}
                                className="px-2 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE] text-[11px] font-medium whitespace-nowrap"
                              >
                                {pill}
                              </span>
                            ))}
                          </div>
                        </td>

                        <td className="py-3 pr-4 pl-2 text-right">
                          <button
                            type="button"
                            onClick={() => onToggleSave(m.startup.id)}
                            aria-label={m.saved ? `Remove ${m.startup.founder.name} from saved` : `Save ${m.startup.founder.name}`}
                            aria-pressed={m.saved}
                            title={m.saved ? "Remove from saved" : "Save founder"}
                            className={`p-1.5 rounded-lg transition-colors ${
                              m.saved
                                ? "text-[#0A45FF] bg-[#EEF3FF]"
                                : "text-slate-600 hover:text-slate-900"
                            }`}
                          >
                            <Bookmark
                              className="w-4 h-4"
                              fill={m.saved ? "currentColor" : "none"}
                            />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Floating Bottom Action Bar */}
      {selectedIds.length > 0 && (
        <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-30 bg-white border border-slate-200 shadow-xl rounded-2xl px-4 py-2.5 flex flex-wrap items-center gap-3">
          <span className="text-xs font-semibold text-slate-800 px-2">
            {selectedIds.length} selected
          </span>

          <select
            aria-label="Select outreach email angle"
            value={angle}
            onChange={(e) => setAngle(e.target.value as EmailAngle)}
            className="text-xs rounded-lg border border-slate-200 px-2.5 py-1.5 bg-slate-50 text-slate-700"
          >
            <option value="founder_chat">Angle: 15-min Founder Chat</option>
            <option value="builder_note">Angle: Technical Builder Note</option>
            <option value="role_pitch">Angle: Direct Role Pitch</option>
          </select>

          <span className="text-[11px] text-slate-600 px-1">
            {ollamaReachable && useOllama
              ? `Ollama (${ollamaModel} · experimental)`
              : "Template mode (grounded-nlg · no live LLM)"}
          </span>

          <button
            type="button"
            onClick={() => setSelectedIds([])}
            className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium text-slate-600 hover:bg-slate-50"
          >
            Clear selection
          </button>

          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium shadow-sm disabled:opacity-60"
          >
            {generating ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Drafting...
              </>
            ) : (
              <>
                <Sparkles className="w-3.5 h-3.5" />
                {ollamaReachable && useOllama
                  ? `Generate ${selectedIds.length} draft${selectedIds.length > 1 ? "s" : ""}`
                  : `Generate ${selectedIds.length} template draft${selectedIds.length > 1 ? "s" : ""}`}
              </>
            )}
          </button>
        </div>
      )}
    </div>
  );
}
