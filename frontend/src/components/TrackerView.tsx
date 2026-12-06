import { useMemo, useState } from "react";
import {
  CalendarClock,
  Eye,
  Kanban,
  LayoutList,
  MessageSquarePlus,
  Search,
  X,
} from "lucide-react";
import { api } from "../api";
import type { OutreachItem, OutreachStatus } from "../types";

interface TrackerViewProps {
  outreach: OutreachItem[];
  onRefresh: () => Promise<void>;
  onFollowUpCreated: () => void;
}

const STATUS_OPTIONS: { value: OutreachStatus; label: string; style: string }[] = [
  { value: "test_sent", label: "Contacted (Test)", style: "bg-[#EEF3FF] text-[#1D4ED8] border-[#DBE6FE]" },
  { value: "replied", label: "Replied", style: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  { value: "chat_booked", label: "Meeting Set", style: "bg-violet-50 text-violet-700 border-violet-200" },
  { value: "completed", label: "Completed", style: "bg-slate-900 text-white border-slate-900" },
  { value: "follow_up_due", label: "Follow-up Due", style: "bg-amber-50 text-amber-800 border-amber-200" },
  { value: "no_reply", label: "No Reply", style: "bg-slate-100 text-slate-600 border-slate-200" },
  { value: "closed", label: "Closed", style: "bg-rose-50 text-rose-700 border-rose-200" },
];

const KANBAN_COLUMNS: {
  id: string;
  title: string;
  subtitle: string;
  targetStatus: OutreachStatus;
  matches: (st: OutreachStatus) => boolean;
}[] = [
  {
    id: "contacted",
    title: "Contacted",
    subtitle: "Waiting for a response",
    targetStatus: "test_sent",
    matches: (st) => st === "test_sent" || st === "follow_up_due" || st === "no_reply",
  },
  {
    id: "replied",
    title: "Replied",
    subtitle: "Ready for your next move",
    targetStatus: "replied",
    matches: (st) => st === "replied",
  },
  {
    id: "meeting_set",
    title: "Meeting set",
    subtitle: "Upcoming conversations",
    targetStatus: "chat_booked",
    matches: (st) => st === "chat_booked",
  },
  {
    id: "completed",
    title: "Completed",
    subtitle: "Chats you have had",
    targetStatus: "completed",
    matches: (st) => st === "completed" || st === "closed",
  },
];

export function TrackerView({ outreach, onRefresh, onFollowUpCreated }: TrackerViewProps) {
  const [viewMode, setViewMode] = useState<"board" | "table">("board");
  const [search, setSearch] = useState("");
  const [emlPreview, setEmlPreview] = useState<OutreachItem | null>(null);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [noteDraft, setNoteDraft] = useState("");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return outreach;
    return outreach.filter((o) =>
      `${o.company} ${o.founder_name} ${o.founder_role} ${o.notes}`.toLowerCase().includes(q)
    );
  }, [outreach, search]);

  const handleStatusChange = async (id: string, status: OutreachStatus) => {
    await api.updateOutreach(id, { status });
    await onRefresh();
  };

  const handleSaveNotes = async (id: string) => {
    await api.updateOutreach(id, { notes: noteDraft });
    setEditingNoteId(null);
    await onRefresh();
  };

  const handleFollowUp = async (id: string) => {
    await api.createFollowUp(id);
    await onRefresh();
    onFollowUpCreated();
  };

  return (
    <div className="min-h-full bg-[#FAFBFD] p-3.5 sm:p-6">
      <div className="max-w-7xl mx-auto space-y-5 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0">
            <h1 className="font-serif text-2xl font-medium text-slate-900">Pipeline</h1>
            <p className="text-xs text-slate-600 mt-0.5">
              Move each founder from Contacted → Replied → Meeting set → Completed
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <div className="relative flex-1 min-w-[160px] sm:flex-initial">
              <Search className="w-3.5 h-3.5 text-slate-600 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                aria-label="Search pipeline outreach by founder or startup"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search by founder or startup..."
                className="w-full sm:w-auto pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs focus:outline-none focus:border-[#0A45FF]"
              />
            </div>

            <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 shrink-0">
              <button
                type="button"
                onClick={() => setViewMode("board")}
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                  viewMode === "board"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-800"
                }`}
              >
                <Kanban className="w-3.5 h-3.5" />
                Board
              </button>
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-colors ${
                  viewMode === "table"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-800"
                }`}
              >
                <LayoutList className="w-3.5 h-3.5" />
                Table
              </button>
            </div>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200/90 py-16 text-center space-y-2">
            <CalendarClock className="w-6 h-6 text-slate-300 mx-auto" />
            <p className="text-sm text-slate-600">No outreach logged yet.</p>
            <p className="text-xs text-slate-600">
              Generate drafts in People and test-send one in Messages to populate your Pipeline.
            </p>
          </div>
        ) : viewMode === "board" ? (
          /* Mapped-style 4-Column Pipeline Kanban Board */
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4 items-start">
            {KANBAN_COLUMNS.map((col) => {
              const items = filtered.filter((o) => col.matches(o.status));
              return (
                <div
                  key={col.id}
                  className="bg-slate-100/70 rounded-2xl border border-slate-200/80 p-3 space-y-3 min-h-[340px]"
                >
                  <div className="flex items-start justify-between px-1">
                    <div>
                      <div className="text-sm font-semibold text-slate-900">{col.title}</div>
                      <div className="text-[11px] text-slate-600">{col.subtitle}</div>
                    </div>
                    <span className="text-xs font-semibold text-[#0A45FF] tabular-nums">
                      {items.length}
                    </span>
                  </div>

                  <div className="space-y-2.5">
                    {items.map((item) => {
                      const initials = item.founder_name
                        .split(" ")
                        .map((p) => p[0])
                        .slice(0, 2)
                        .join("");
                      return (
                        <div
                          key={item.id}
                          className="bg-white rounded-xl border border-slate-200/90 p-3.5 shadow-xs space-y-2.5"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="flex items-center gap-2.5 min-w-0">
                              <div className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-xs font-semibold text-slate-700 shrink-0">
                                {initials}
                              </div>
                              <div className="min-w-0">
                                <div className="text-xs font-semibold text-slate-900 truncate">
                                  {item.founder_name}
                                </div>
                                <div className="text-[11px] text-slate-600 truncate">
                                  {item.founder_role} at {item.company}
                                </div>
                              </div>
                            </div>
                            <span
                              title="Pool-relative prototype rank index (not calibrated probability)"
                              className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-semibold shrink-0"
                            >
                              Pool idx {item.match_score}
                            </span>
                          </div>

                          {/* Days elapsed + Next Step link (like Mapped cards) */}
                          <div className="flex items-center gap-2 text-[11px]">
                            <span className="text-slate-600 shrink-0">
                              {item.days_since_sent === 0 ? "Today" : `${item.days_since_sent}d ago`}
                            </span>
                            {editingNoteId === item.id ? (
                              <div className="flex gap-1 flex-1">
                                <input
                                  type="text"
                                  aria-label={`Next step note for ${item.founder_name}`}
                                  value={noteDraft}
                                  onChange={(e) => setNoteDraft(e.target.value)}
                                  className="flex-1 rounded border border-slate-200 px-1.5 py-0.5 text-[11px]"
                                  placeholder="Next step..."
                                />
                                <button
                                  onClick={() => handleSaveNotes(item.id)}
                                  className="px-2 py-0.5 rounded bg-[#0A45FF] text-white text-[10px]"
                                >
                                  Save
                                </button>
                              </div>
                            ) : (
                              <button
                                onClick={() => {
                                  setEditingNoteId(item.id);
                                  setNoteDraft(item.notes || "");
                                }}
                                className="text-[#0A45FF] font-medium hover:underline truncate text-left"
                              >
                                {item.notes || "+ Set next step"}
                              </button>
                            )}
                          </div>

                          {/* Stage Selector & Quick Actions */}
                          <div className="pt-2 border-t border-slate-100 flex items-center justify-between gap-2">
                            <select
                              aria-label={`Update pipeline stage for ${item.founder_name}`}
                              value={item.status}
                              onChange={(e) =>
                                handleStatusChange(item.id, e.target.value as OutreachStatus)
                              }
                              className="text-[11px] rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-slate-700"
                            >
                              {STATUS_OPTIONS.map((opt) => (
                                <option key={opt.value} value={opt.value}>
                                  {opt.label}
                                </option>
                              ))}
                            </select>
                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => setEmlPreview(item)}
                                aria-label={`View .eml preview for ${item.founder_name}`}
                                title="View .eml"
                                className="p-1 rounded border border-slate-200 text-slate-600 hover:text-slate-900"
                              >
                                <Eye className="w-3 h-3" aria-hidden="true" />
                              </button>
                              <button
                                onClick={() => handleFollowUp(item.id)}
                                aria-label={`Preview follow-up for ${item.founder_name}`}
                                title={
                                  item.channel === "SMTP Self-Test"
                                    ? "Draft Follow-up"
                                    : "Preview Follow-up Template (Simulated Only)"
                                }
                                className="p-1 rounded bg-[#EEF3FF] text-[#0A45FF] hover:bg-[#DBE6FE]"
                              >
                                <MessageSquarePlus className="w-3 h-3" aria-hidden="true" />
                              </button>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                    {items.length === 0 && (
                      <div className="py-8 text-center text-[11px] text-slate-600">
                        No cards in {col.title.toLowerCase()}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          /* Table View */
          <div className="bg-white rounded-2xl border border-slate-200/90 shadow-xs overflow-hidden min-w-0 max-w-full">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-[11px] font-semibold uppercase tracking-wider text-slate-600 bg-slate-50/50">
                    <th className="py-3 px-4">Startup & Founder</th>
                    <th className="py-3 px-3">Match</th>
                    <th className="py-3 px-3">Channel</th>
                    <th className="py-3 px-3">Days Elapsed</th>
                    <th className="py-3 px-3">Status</th>
                    <th className="py-3 px-3">Next Step</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((item) => {
                    const st =
                      STATUS_OPTIONS.find((s) => s.value === item.status) || STATUS_OPTIONS[0];
                    return (
                      <tr key={item.id} className="hover:bg-slate-50/60">
                        <td className="py-3.5 px-4">
                          <div className="font-medium text-slate-900">{item.company}</div>
                          <div className="text-xs text-slate-600">
                            {item.founder_name} · {item.founder_role}
                          </div>
                        </td>
                        <td className="py-3.5 px-3">
                          <span
                            title="Pool-relative prototype rank index (not calibrated probability)"
                            className="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-xs font-semibold tabular-nums"
                          >
                            {item.match_score} idx
                          </span>
                        </td>
                        <td className="py-3.5 px-3 text-xs text-slate-600">
                          <div>{item.channel}</div>
                          <div className="text-[11px] text-slate-600">{item.recipient_display}</div>
                        </td>
                        <td className="py-3.5 px-3 text-xs text-slate-700 tabular-nums">
                          {item.days_since_sent === 0 ? "Today" : `${item.days_since_sent}d ago`}
                        </td>
                        <td className="py-3.5 px-3">
                          <select
                            aria-label={`Update pipeline stage for ${item.founder_name}`}
                            value={item.status}
                            onChange={(e) =>
                              handleStatusChange(item.id, e.target.value as OutreachStatus)
                            }
                            className={`text-xs font-medium rounded-full border px-2.5 py-1 focus:outline-none ${st.style}`}
                          >
                            {STATUS_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="py-3.5 px-3 text-xs max-w-[240px]">
                          {editingNoteId === item.id ? (
                            <div className="flex gap-1">
                              <input
                                type="text"
                                aria-label={`Next step note for ${item.founder_name}`}
                                value={noteDraft}
                                onChange={(e) => setNoteDraft(e.target.value)}
                                className="flex-1 rounded-lg border border-slate-200 px-2 py-1 text-xs"
                                placeholder="Add next step..."
                              />
                              <button
                                onClick={() => handleSaveNotes(item.id)}
                                className="px-2 py-1 rounded-lg bg-[#0A45FF] text-white text-[11px]"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <button
                              onClick={() => {
                                setEditingNoteId(item.id);
                                setNoteDraft(item.notes || "");
                              }}
                              className="text-left text-[#0A45FF] hover:underline"
                            >
                              {item.notes || (
                                <span className="text-slate-600 italic">+ Add next step</span>
                              )}
                            </button>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              onClick={() => setEmlPreview(item)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs text-slate-600 hover:bg-slate-50"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              .eml
                            </button>
                            <button
                              onClick={() => handleFollowUp(item.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#EEF3FF] text-[#0A45FF] hover:bg-[#DBE6FE] text-xs font-medium"
                            >
                              <MessageSquarePlus className="w-3.5 h-3.5" />
                              {item.channel === "SMTP Self-Test" ? "Follow-up" : "Preview Follow-up"}
                            </button>
                          </div>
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

      {/* EML Preview Modal */}
      {emlPreview && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="RFC-2822 Message Preview"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 p-4"
        >
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-lg w-full p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-xl font-medium text-slate-900">
                RFC-2822 Message Preview
              </h3>
              <button
                onClick={() => setEmlPreview(null)}
                aria-label="Close EML preview"
                className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
            <pre className="bg-slate-50 border border-slate-200 rounded-xl p-4 text-xs text-slate-700 whitespace-pre-wrap overflow-x-auto">
              {emlPreview.eml_preview}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
