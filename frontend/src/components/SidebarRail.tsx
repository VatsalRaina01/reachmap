import {
  Bookmark,
  CheckCircle2,
  FileUser,
  FlaskConical,
  Gauge,
  Kanban,
  Mail,
  Users,
} from "lucide-react";

export type WorkspaceTab =
  | "onboarding"
  | "dashboard"
  | "people"
  | "saved"
  | "tracker"
  | "messages"
  | "email_lab";

interface SidebarRailProps {
  activeTab: WorkspaceTab;
  onSelectTab: (tab: WorkspaceTab) => void;
  hasProfile: boolean;
  draftsCount: number;
  outreachCount: number;
  savedCount: number;
}

export function SidebarRail({
  activeTab,
  onSelectTab,
  hasProfile,
  draftsCount,
  outreachCount,
  savedCount,
}: SidebarRailProps) {
  const navItems: {
    id: WorkspaceTab;
    label: string;
    icon: typeof Users;
    badge?: number;
    disabled?: boolean;
  }[] = [
    { id: "dashboard", label: "Dashboard", icon: Gauge, disabled: !hasProfile },
    { id: "people", label: "People (Table & Dossier)", icon: Users, disabled: !hasProfile },
    { id: "saved", label: "Saved Founders", icon: Bookmark, badge: savedCount || undefined, disabled: !hasProfile },
    { id: "tracker", label: "Pipeline", icon: Kanban, badge: outreachCount || undefined, disabled: !hasProfile },
    { id: "messages", label: "Messages", icon: Mail, badge: draftsCount || undefined, disabled: !hasProfile },
    { id: "email_lab", label: "Email Finder Lab", icon: FlaskConical },
  ];

  return (
    <aside
      aria-label="Workspace navigation"
      className="w-12 sm:w-16 shrink-0 border-r border-slate-200/90 bg-white/95 flex flex-col items-center py-4 justify-between"
    >
      <div className="flex flex-col items-center gap-2 w-full px-1 sm:px-2">
        <button
          onClick={() => onSelectTab(hasProfile ? "dashboard" : "onboarding")}
          title="ReachMap"
          aria-label="ReachMap Home"
          className="w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-[#0A45FF] text-white flex items-center justify-center font-serif font-semibold text-lg shadow-sm mb-3 hover:bg-[#0838D6] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] transition-colors"
        >
          R
        </button>

        {navItems.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <div key={item.id} className="relative">
              <button
                disabled={item.disabled}
                onClick={() => onSelectTab(item.id)}
                title={item.disabled ? `${item.label} (load a profile first)` : item.label}
                aria-label={item.label}
                aria-current={active ? "page" : undefined}
                className={`w-9 h-9 sm:w-11 sm:h-11 rounded-xl flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] transition-all ${
                  active
                    ? "bg-[#EEF3FF] text-[#0A45FF] shadow-xs ring-1 ring-[#DBE6FE]"
                    : item.disabled
                    ? "text-slate-300 cursor-not-allowed"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon className="w-5 h-5" aria-hidden="true" />
              </button>
              {item.badge ? (
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#0A45FF] text-white text-[10px] font-semibold flex items-center justify-center"
                >
                  {item.badge}
                </span>
              ) : null}
            </div>
          );
        })}
      </div>

      <div className="flex flex-col items-center gap-2 px-1 sm:px-2">
        <button
          onClick={() => onSelectTab("onboarding")}
          title="Edit Background & CV"
          aria-label="Edit Background & CV"
          aria-current={activeTab === "onboarding" ? "page" : undefined}
          className={`w-9 h-9 sm:w-11 sm:h-11 rounded-xl flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] transition-all ${
            activeTab === "onboarding"
              ? "bg-[#EEF3FF] text-[#0A45FF] ring-1 ring-[#DBE6FE]"
              : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          }`}
        >
          <FileUser className="w-5 h-5" />
        </button>
        {hasProfile ? (
          <div title="Profile parsed & active" className="text-emerald-600 p-1">
            <CheckCircle2 className="w-4 h-4" />
          </div>
        ) : null}
      </div>
    </aside>
  );
}
