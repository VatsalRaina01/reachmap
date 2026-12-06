import type { WorkspaceTab } from "../components/SidebarRail";

const TAB_TO_HASH: Record<WorkspaceTab, string> = {
  onboarding: "#/onboarding",
  dashboard: "#/dashboard",
  people: "#/people",
  saved: "#/saved",
  messages: "#/messages",
  tracker: "#/tracker",
  email_lab: "#/email-lab",
};

const HASH_TO_TAB: Record<string, WorkspaceTab> = {
  "": "onboarding",
  "#": "onboarding",
  "#/": "onboarding",
  "#/onboarding": "onboarding",
  "#/dashboard": "dashboard",
  "#/people": "people",
  "#/saved": "saved",
  "#/messages": "messages",
  "#/tracker": "tracker",
  "#/email-lab": "email_lab",
};

export function parseTabFromHash(hash: string): WorkspaceTab | null {
  const norm = hash.trim().toLowerCase().replace(/\/+$/, "");
  return HASH_TO_TAB[norm] ?? null;
}

export function tabToHash(tab: WorkspaceTab): string {
  return TAB_TO_HASH[tab] || "#/onboarding";
}

export function tabRequiresProfile(tab: WorkspaceTab): boolean {
  return tab !== "onboarding" && tab !== "email_lab";
}
