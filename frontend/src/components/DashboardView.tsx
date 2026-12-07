import {
  ArrowRight,
  FileUser,
  FlaskConical,
  Mail,
  Sparkles,
  Users,
} from "lucide-react";
import type { DataScopeStats, EmailDraft, MatchedStartup, OutreachItem, UserProfile } from "../types";

interface DashboardViewProps {
  profile: UserProfile;
  matches: MatchedStartup[];
  drafts: EmailDraft[];
  outreach: OutreachItem[];
  dataScope?: DataScopeStats;
  ollamaReachable?: boolean;
  useOllama?: boolean;
  onOpenMessages: () => void;
  onOpenPeople: () => void;
  onOpenPipeline: () => void;
  onOpenOnboarding: () => void;
  onOpenEmailLab: () => void;
  onQuickDraftTop5: () => Promise<void>;
}

export function DashboardView({
  profile,
  matches,
  drafts,
  outreach,
  dataScope,
  ollamaReachable = false,
  useOllama = false,
  onOpenMessages,
  onOpenPeople,
  onOpenPipeline,
  onOpenOnboarding,
  onOpenEmailLab,
  onQuickDraftTop5,
}: DashboardViewProps) {
  const readyDrafts = drafts.filter((d) => d.status === "drafted");
  const sentCount = outreach.length;
  const repliedCount = outreach.filter((o) => o.status === "replied").length;
  const bookedCount = outreach.filter((o) => o.status === "chat_booked").length;
  const completedCount = outreach.filter((o) => o.status === "completed").length;

  // Build a 20-column x 7-row Mapped-style activity heatmap reflecting outreach volume
  const totalCells = 20 * 7;
  const recentIntensity = Math.min(28, sentCount * 3 + readyDrafts.length);
  const cells = Array.from({ length: totalCells }, (_, idx) => {
    const distFromEnd = totalCells - 1 - idx;
    if (distFromEnd >= recentIntensity) return 0;
    if (sentCount > 0 && distFromEnd < sentCount * 2) return 4;
    if (distFromEnd % 3 === 0) return 3;
    return distFromEnd % 2 === 0 ? 2 : 1;
  });

  const cellColors = [
    "bg-slate-100",
    "bg-[#DBE6FE]",
    "bg-[#93B4FD]",
    "bg-[#3B71FE]",
    "bg-[#0A45FF]",
  ];

  return (
    <div className="min-h-full min-w-0 bg-[#FAFBFD] p-3.5 sm:p-6">
      <div className="max-w-7xl mx-auto space-y-5 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="font-serif text-2xl font-medium text-slate-900">Dashboard</h1>
            <p className="text-xs text-slate-600 mt-0.5 break-words">
              Welcome back, {profile.extracted.name || "Builder"} · {matches.length} curated Indian
              startups ({dataScope ? `${dataScope.all_four_fields_screened}/${matches.length}` : "curated"}{" "}
              4/4 HTML-screened · automated keyword check ≠ human proof · internal prototype ranker)
            </p>
          </div>
          {readyDrafts.length === 0 && matches.length > 0 && (
            <button
              onClick={onQuickDraftTop5}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-xs font-medium shadow-sm"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {ollamaReachable && useOllama ? "Draft Top 5 (Ollama Experimental)" : "Draft Top 5 (Template)"}
            </button>
          )}
        </div>

        {/* Top Row: Ready to Send + Quick Shortcuts (Mapped Dashboard pattern) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 min-w-0">
          <div className="lg:col-span-8 min-w-0 bg-white rounded-2xl border border-slate-200/90 p-4 sm:p-5 shadow-xs flex flex-col justify-between">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="text-sm font-semibold text-slate-900">
                  Ready to send{" "}
                  <span className="ml-1 text-xs font-medium text-slate-600">
                    {readyDrafts.length}
                  </span>
                </div>
                <button
                  onClick={onOpenPeople}
                  className="text-xs text-slate-600 hover:text-[#0A45FF] inline-flex items-center gap-1 shrink-0"
                >
                  <Users className="w-3.5 h-3.5" />
                  Browse all {matches.length} matches
                </button>
              </div>

              {readyDrafts.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-4 sm:p-5 text-center space-y-2">
                  <p className="text-xs text-slate-600">
                    No drafts queued yet. Pick founders in People or auto-draft your top matches.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2">
                    <button
                      onClick={onOpenPeople}
                      className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-xs font-medium text-slate-700 hover:border-[#0A45FF]"
                    >
                      Open People Table
                    </button>
                    <button
                      onClick={onQuickDraftTop5}
                      className="px-3 py-1.5 rounded-lg bg-[#0A45FF] text-white text-xs font-medium"
                    >
                      {ollamaReachable && useOllama ? "Draft Top 5 (Ollama)" : "Draft Top 5 (Template)"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="divide-y divide-slate-100 border border-slate-100 rounded-xl overflow-hidden min-w-0">
                  {readyDrafts.slice(0, 4).map((d) => (
                    <button
                      key={d.id}
                      onClick={onOpenMessages}
                      className="w-full min-w-0 max-w-full overflow-hidden px-3 sm:px-4 py-2.5 text-left hover:bg-slate-50 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 sm:gap-3 transition-colors"
                    >
                      <div className="text-xs min-w-0 max-w-full truncate">
                        <span className="font-semibold text-slate-900">{d.founder_name}</span>{" "}
                        <span className="text-slate-600">· {d.company}</span>
                      </div>
                      <span className="text-[11px] text-slate-600 truncate min-w-0 max-w-full sm:max-w-[260px] block">
                        {d.subject}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {readyDrafts.length > 0 && (
              <div className="pt-3 mt-2">
                <button
                  onClick={onOpenMessages}
                  className="text-xs font-semibold text-[#0A45FF] hover:underline inline-flex items-center gap-1"
                >
                  Review all {readyDrafts.length} drafts
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>

          <div className="lg:col-span-4 min-w-0 flex flex-col gap-3">
            <button
              onClick={onOpenOnboarding}
              className="bg-white rounded-2xl border border-slate-200/90 hover:border-[#0A45FF] p-4 text-left shadow-xs transition-colors"
            >
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                <FileUser className="w-4 h-4 text-[#0A45FF]" />
                Improve your profile
              </div>
              <p className="text-xs text-slate-600 mt-1">
                Update CV or targeting answers ({profile.extracted.skills.length} skills extracted).
              </p>
            </button>

            <button
              onClick={onOpenEmailLab}
              className="bg-white rounded-2xl border border-slate-200/90 hover:border-[#0A45FF] p-4 text-left shadow-xs transition-colors"
            >
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                <FlaskConical className="w-4 h-4 text-[#0A45FF]" />
                Email Discovery & Cost Lab
              </div>
              <p className="text-xs text-slate-600 mt-1">
                Inspect MX/SPF/DMARC DNS records & cost per 1,000 founders.
              </p>
            </button>
          </div>
        </div>

        {/* Safe Test Budget Bar */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-4 sm:p-5 shadow-xs space-y-2.5 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-1 text-xs">
            <span className="font-semibold text-slate-700">Test sends logged</span>
            <span className="text-slate-600">Safe sandbox mode (real founder domains blocked)</span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-serif text-2xl font-semibold text-slate-900 tabular-nums">
              {sentCount}
            </span>
            <span className="text-xs text-slate-600">
              of {matches.length} curated Indian startups contacted in test mode
            </span>
          </div>
          <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-[#0A45FF] transition-all"
              style={{
                width: `${Math.max(4, Math.round((sentCount / Math.max(1, matches.length)) * 100))}%`,
              }}
            />
          </div>
        </div>

        {/* Activity Heatmap + Funnel Metrics */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-4 sm:p-5 shadow-xs space-y-4 min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-900">Activity</h2>
            <div className="flex items-center gap-1.5 text-[11px] text-slate-600">
              <span>Less</span>
              {cellColors.map((cls, i) => (
                <span key={i} className={`w-3 h-3 rounded-xs ${cls}`} />
              ))}
              <span>More</span>
            </div>
          </div>

          <div className="grid grid-flow-col grid-rows-7 gap-1.5 overflow-x-auto py-1">
            {cells.map((lvl, idx) => (
              <div
                key={idx}
                className={`w-3.5 h-3.5 rounded-[3px] ${cellColors[lvl]} transition-colors`}
                title={`Activity level ${lvl}`}
              />
            ))}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 pt-3 border-t border-slate-100">
            {[
              { label: "Contacted (Test)", value: sentCount, onClick: onOpenPipeline },
              { label: "Replied", value: repliedCount, onClick: onOpenPipeline },
              { label: "Chats Booked", value: bookedCount, onClick: onOpenPipeline },
              { label: "Completed", value: completedCount, onClick: onOpenPipeline },
            ].map((stat) => (
              <button
                key={stat.label}
                onClick={stat.onClick}
                className="text-left hover:bg-slate-50 rounded-xl p-2 transition-colors"
              >
                <div className="font-serif text-2xl font-semibold text-slate-900 tabular-nums">
                  {stat.value}
                </div>
                <div className="text-xs text-slate-600 flex items-center gap-1">
                  <Mail className="w-3 h-3 text-[#0A45FF]" />
                  {stat.label}
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
