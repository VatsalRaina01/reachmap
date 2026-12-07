import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { DashboardView } from "./components/DashboardView";
import { EmailLabView } from "./components/EmailLabView";
import { MessagesView } from "./components/MessagesView";
import { OnboardingView } from "./components/OnboardingView";
import { PeopleView } from "./components/PeopleView";
import { ProfileDrawer } from "./components/ProfileDrawer";
import { SidebarRail, type WorkspaceTab } from "./components/SidebarRail";
import { TrackerView } from "./components/TrackerView";
import { parseTabFromHash, tabRequiresProfile, tabToHash } from "./utils/routing";
import type {
  EmailAngle,
  EmailDraft,
  HealthInfo,
  MatchedStartup,
  OutreachItem,
  SampleProfile,
  UserProfile,
} from "./types";

export default function App() {
  const [tab, setTab] = useState<WorkspaceTab>(() => {
    if (typeof window !== "undefined") {
      return parseTabFromHash(window.location.hash) || "onboarding";
    }
    return "onboarding";
  });
  const [focusDeleteTrigger, setFocusDeleteTrigger] = useState(0);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [samples, setSamples] = useState<SampleProfile[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [matches, setMatches] = useState<MatchedStartup[]>([]);
  const [loadingMatches, setLoadingMatches] = useState(false);
  const [drafts, setDrafts] = useState<EmailDraft[]>([]);
  const [outreach, setOutreach] = useState<OutreachItem[]>([]);
  const [inspectedMatch, setInspectedMatch] = useState<MatchedStartup | null>(null);
  const [selectedDraftId, setSelectedDraftId] = useState<string | null>(null);
  const [useOllama, setUseOllama] = useState(false);
  const [appError, setAppError] = useState("");
  const [statusAnnouncement, setStatusAnnouncement] = useState("");
  const [loadingInitial, setLoadingInitial] = useState(true);

  const loadWorkspaceData = useCallback(async (profileId: string): Promise<number> => {
    setLoadingMatches(true);
    try {
      const [ranked, drfs, outs] = await Promise.all([
        api.rankMatches({ profile_id: profileId }),
        api.listDrafts(profileId),
        api.listOutreach(profileId),
      ]);
      setMatches(ranked);
      setDrafts(drfs);
      setOutreach(outs);
      setAppError("");
      return ranked.length;
    } catch (err) {
      setAppError(err instanceof Error ? err.message : "Could not load workspace data from backend.");
      throw err;
    } finally {
      setLoadingMatches(false);
    }
  }, []);

  const loadInitial = useCallback(async () => {
    setLoadingInitial(true);
    setAppError("");
    try {
      const [h, smps, latest] = await Promise.all([
        api.health(),
        api.sampleProfiles(),
        api.latestProfile(),
      ]);
      setHealth(h);
      setSamples(smps);
      if (latest) {
        setProfile(latest);
        await loadWorkspaceData(latest.id);
      }
    } catch (err) {
      setAppError(
        err instanceof Error
          ? `Backend connection issue: ${err.message}`
          : "Could not reach ReachMap backend API."
      );
    } finally {
      setLoadingInitial(false);
    }
  }, [loadWorkspaceData]);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  const navigateTab = useCallback((nextTab: WorkspaceTab) => {
    setTab(nextTab);
    setStatusAnnouncement(`Navigated to ${nextTab.replace("_", " ")} view.`);
    if (typeof window !== "undefined") {
      const targetHash = tabToHash(nextTab);
      if (window.location.hash !== targetHash) {
        window.location.hash = targetHash;
      }
    }
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const canonicalHash = tabToHash(tab);
    if (window.location.hash !== canonicalHash) {
      window.location.hash = canonicalHash;
    }
    const onHashChange = () => {
      const parsed = parseTabFromHash(window.location.hash);
      if (!parsed) {
        navigateTab("onboarding");
        return;
      }
      if (!profile && tabRequiresProfile(parsed)) {
        navigateTab("onboarding");
        return;
      }
      setTab(parsed);
    };
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, [profile, tab, navigateTab]);

  useEffect(() => {
    if (!loadingInitial && !profile && tabRequiresProfile(tab)) {
      navigateTab("onboarding");
    }
  }, [loadingInitial, profile, tab, navigateTab]);

  const handleProfileReady = async (newProfile: UserProfile) => {
    setProfile(newProfile);
    try {
      const count = await loadWorkspaceData(newProfile.id);
      navigateTab("people");
      setStatusAnnouncement(`Ranked ${count} curated Indian startup founders. Switched to People view.`);
    } catch {
      // appError is set in loadWorkspaceData; keep user on current screen instead of showing empty People
    }
  };

  const handleSessionDeleted = async () => {
    try {
      await api.deleteSessionData();
      setProfile(null);
      setMatches([]);
      setDrafts([]);
      setOutreach([]);
      setSelectedDraftId(null);
      setInspectedMatch(null);
      setAppError("");
      navigateTab("onboarding");
      setStatusAnnouncement("All session profiles, drafts, saved flags, and outreach records deleted.");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to delete session data.";
      setAppError(msg);
      throw err;
    }
  };

  const handleToggleSave = async (startupId: string) => {
    if (!profile) return;
    try {
      const res = await api.toggleSave(startupId, profile.id);
      setMatches((prev) =>
        prev.map((m) => (m.startup.id === startupId ? { ...m, saved: res.saved } : m))
      );
      setStatusAnnouncement(res.saved ? "Founder added to Saved list." : "Founder removed from Saved list.");
    } catch (err) {
      setAppError(err instanceof Error ? err.message : "Could not update saved state.");
    }
  };

  const handleGenerateDrafts = async (
    startupIds: string[],
    angle: EmailAngle,
    ollamaOverride?: boolean
  ) => {
    if (!profile) return;
    const effectiveOllama =
      Boolean(health?.ollama_reachable) && (ollamaOverride ?? useOllama);
    try {
      const created = await api.generateDrafts({
        profile_id: profile.id,
        startup_ids: startupIds,
        angle,
        use_ollama: effectiveOllama,
      });
      if (created.length > 0) {
        setSelectedDraftId(created[0].id);
      }
      await loadWorkspaceData(profile.id);
      navigateTab("messages");
      setStatusAnnouncement(`Generated ${created.length} outreach draft${created.length === 1 ? "" : "s"}.`);
    } catch (err) {
      setAppError(err instanceof Error ? err.message : "Draft generation failed.");
      throw err;
    }
  };

  const handleQuickDraftTop5 = async () => {
    const top5 = matches.slice(0, 5).map((m) => m.startup.id);
    if (top5.length > 0) {
      await handleGenerateDrafts(top5, "founder_chat");
    }
  };

  const handleCloseDrawer = useCallback(() => {
    setInspectedMatch(null);
  }, []);

  const activeDraftsCount = drafts.filter((d) => d.status === "drafted").length;
  const savedCount = matches.filter((m) => m.saved).length;

  return (
    <div className="min-h-screen w-full flex bg-[#FAFBFD] text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-[#0A45FF] focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>
      <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
        {statusAnnouncement}
      </div>
      <SidebarRail
        activeTab={tab}
        onSelectTab={navigateTab}
        hasProfile={Boolean(profile)}
        draftsCount={activeDraftsCount}
        outreachCount={outreach.length}
        savedCount={savedCount}
      />

      <div className="flex-1 flex flex-col min-w-0 overflow-x-hidden">
        {/* Compact Top Runtime Status Bar (responsive on mobile/narrow screens) */}
        <header className="min-h-11 border-b border-slate-200/80 bg-white/80 px-3 sm:px-5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className="font-serif text-base font-medium text-slate-900">ReachMap</span>
            <span className="text-slate-300">/</span>
            <span className="text-slate-600 hidden sm:inline">Indian Startup Cold-Outreach Studio</span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
            {health ? (
              <>
                <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                  {health.startups_count} curated startups
                  {health.data_scope
                    ? ` · ${health.data_scope.all_four_fields_screened}/${health.startups_count} 4/4 HTML-screened`
                    : ""}
                </span>
                <span className="px-2 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] font-medium">
                  {health.embedding_mode} + BM25 (RRF)
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full font-medium ${
                    health.ollama_reachable
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {health.ollama_reachable
                    ? `Local Ollama ready (${health.ollama_model})`
                    : "Template Personalization (grounded-nlg)"}
                </span>
                {(health.deployed_commit && health.deployed_commit !== "unknown"
                  ? health.deployed_commit
                  : typeof document !== "undefined"
                  ? document.querySelector('meta[name="reachmap-commit"]')?.getAttribute("content") || ""
                  : "") && (
                  <span
                    data-testid="deployed-commit-badge"
                    className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 font-mono"
                    title="Deployed git commit reported by /api/health and SSR header"
                  >
                    commit{" "}
                    {health.deployed_commit && health.deployed_commit !== "unknown"
                      ? health.deployed_commit
                      : document.querySelector('meta[name="reachmap-commit"]')?.getAttribute("content")}
                  </span>
                )}
              </>
            ) : loadingInitial ? (
              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                Connecting to backend...
              </span>
            ) : (
              <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 font-medium">
                Backend unreachable
              </span>
            )}
          </div>
        </header>

        {appError && (
          <div
            role="alert"
            className="border-b border-rose-200 bg-rose-50 px-4 md:px-5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs text-rose-800"
          >
            <span>{appError}</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void loadInitial()}
                className="px-2.5 py-1 rounded-lg bg-white border border-rose-200 font-medium hover:bg-rose-100/60"
              >
                Retry
              </button>
              <button
                type="button"
                onClick={() => setAppError("")}
                className="px-2 py-1 text-rose-600 hover:underline"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {/* Guided 4-Step Destination Workflow Strip + Dedicated Data Deletion Shortcut */}
        <nav
          aria-label="Primary workflow steps"
          className="border-b border-slate-200/70 bg-slate-50/80 px-3 sm:px-5 py-1.5 flex items-center justify-between gap-2 overflow-x-auto text-[11px]"
        >
          <div className="flex items-center gap-1.5 shrink-0">
            {(
              [
                { step: "1", label: "Sample / CV", target: "onboarding" as WorkspaceTab, enabled: true },
                { step: "2", label: "Ranked People & Sources", target: "people" as WorkspaceTab, enabled: Boolean(profile) },
                { step: "3", label: "Draft & Token/Metric Check", target: "messages" as WorkspaceTab, enabled: Boolean(profile) },
                { step: "4", label: "Outbox & Pipeline", target: "tracker" as WorkspaceTab, enabled: Boolean(profile) },
              ]
            ).map((item, i) => {
              const isCurrent = tab === item.target;
              return (
                <div key={item.step} className="flex items-center gap-1.5 shrink-0">
                  {i > 0 && <span className="text-slate-300">→</span>}
                  <button
                    type="button"
                    disabled={!item.enabled}
                    aria-current={isCurrent ? "step" : undefined}
                    onClick={() => navigateTab(item.target)}
                    className={`px-2 py-0.5 rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] ${
                      isCurrent
                        ? "bg-[#EEF3FF] text-[#0A45FF]"
                        : item.enabled
                        ? "text-slate-600 hover:bg-slate-200/60 hover:text-slate-900"
                        : "text-slate-600 cursor-not-allowed"
                    }`}
                  >
                    {item.step}. {item.label}
                  </button>
                </div>
              );
            })}
          </div>
          {profile && (
            <button
              type="button"
              onClick={() => {
                navigateTab("onboarding");
                setFocusDeleteTrigger((c) => c + 1);
              }}
              className="shrink-0 px-2 py-0.5 rounded-md text-rose-700 hover:bg-rose-50 font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500"
            >
              Manage / Delete Data
            </button>
          )}
        </nav>

        <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 overflow-x-hidden focus:outline-none">
          {tab === "onboarding" && (
            <OnboardingView
              samples={samples}
              startupsCount={health?.startups_count || 50}
              dataScope={health?.data_scope}
              currentProfile={profile}
              publicDemoMode={Boolean(health?.public_demo_mode)}
              profileTtlHours={health?.profile_ttl_hours || 24}
              focusDeleteTrigger={focusDeleteTrigger}
              onProfileReady={handleProfileReady}
              onSessionDeleted={handleSessionDeleted}
            />
          )}

          {tab === "dashboard" && profile && (
            <DashboardView
              profile={profile}
              matches={matches}
              drafts={drafts}
              outreach={outreach}
              dataScope={health?.data_scope}
              ollamaReachable={Boolean(health?.ollama_reachable)}
              useOllama={useOllama}
              onOpenMessages={() => navigateTab("messages")}
              onOpenPeople={() => navigateTab("people")}
              onOpenPipeline={() => navigateTab("tracker")}
              onOpenOnboarding={() => navigateTab("onboarding")}
              onOpenEmailLab={() => navigateTab("email_lab")}
              onQuickDraftTop5={handleQuickDraftTop5}
            />
          )}

          {(tab === "people" || tab === "saved") && (
            <PeopleView
              matches={matches}
              loading={loadingMatches}
              savedOnly={tab === "saved"}
              draftsCount={activeDraftsCount}
              dataScope={health?.data_scope}
              ollamaReachable={Boolean(health?.ollama_reachable)}
              ollamaModel={health?.ollama_model || "mistral:latest"}
              useOllama={useOllama}
              onToggleOllama={setUseOllama}
              onInspectStartup={setInspectedMatch}
              onToggleSave={handleToggleSave}
              onGenerateDrafts={handleGenerateDrafts}
              onViewDrafts={() => navigateTab("messages")}
            />
          )}

          {tab === "messages" && profile && (
            <MessagesView
              profileId={profile.id}
              ollamaReachable={Boolean(health?.ollama_reachable)}
              ollamaModel={health?.ollama_model || "mistral:latest"}
              useOllama={useOllama}
              onToggleOllama={setUseOllama}
              smtpSelfEnabled={Boolean(health?.smtp_self_enabled)}
              publicDemoMode={Boolean(health?.public_demo_mode)}
              selectedDraftId={selectedDraftId}
              drafts={drafts}
              outreach={outreach}
              matches={matches}
              onRefreshData={async () => {
                await loadWorkspaceData(profile.id);
              }}
              onGoToPeople={() => navigateTab("people")}
              onGoToTracker={() => navigateTab("tracker")}
            />
          )}

          {tab === "tracker" && profile && (
            <TrackerView
              outreach={outreach}
              onRefresh={async () => {
                await loadWorkspaceData(profile.id);
              }}
              onFollowUpCreated={() => navigateTab("messages")}
            />
          )}

          {tab === "email_lab" && <EmailLabView dataScope={health?.data_scope} />}
        </main>
      </div>

      <ProfileDrawer
        match={inspectedMatch}
        ollamaReachable={Boolean(health?.ollama_reachable)}
        ollamaModel={health?.ollama_model || "mistral:latest"}
        useOllama={useOllama}
        onToggleOllama={setUseOllama}
        onClose={handleCloseDrawer}
        onDraftSingle={(sid, ollamaFlag) => handleGenerateDrafts([sid], "founder_chat", ollamaFlag)}
      />
    </div>
  );
}
