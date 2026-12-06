import type {
  EmailAngle,
  EmailDraft,
  EmailResearchSample,
  EmailVerifyResult,
  ExtractedFacts,
  HealthInfo,
  MatchedStartup,
  OutreachItem,
  OutreachStatus,
  SampleProfile,
  UserProfile,
} from "./types";

const SESSION_STORAGE_KEY = "reachmap_session_id_v1";
let inMemorySessionId: string | null = null;

function generateRandomSessionId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `rmap_${crypto.randomUUID().replace(/-/g, "")}`;
  }
  if (typeof crypto !== "undefined" && typeof crypto.getRandomValues === "function") {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    return `rmap_${hex}`;
  }
  return `rmap_${Date.now().toString(36)}_${Math.random().toString(36).slice(2)}${Math.random()
    .toString(36)
    .slice(2)}`;
}

export function getSessionId(): string {
  if (inMemorySessionId && /^[A-Za-z0-9_-]{16,128}$/.test(inMemorySessionId)) {
    return inMemorySessionId;
  }
  for (const store of [
    () => window.localStorage,
    () => window.sessionStorage,
  ]) {
    try {
      const s = store();
      const existing = s.getItem(SESSION_STORAGE_KEY);
      if (existing && /^[A-Za-z0-9_-]{16,128}$/.test(existing)) {
        inMemorySessionId = existing;
        return existing;
      }
      const created = generateRandomSessionId();
      s.setItem(SESSION_STORAGE_KEY, created);
      inMemorySessionId = created;
      return created;
    } catch {
      // Storage blocked in private browser context; try next or per-tab memory fallback
    }
  }
  inMemorySessionId = generateRandomSessionId();
  return inMemorySessionId;
}

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers || {});
  headers.set("X-ReachMap-Session", getSessionId());
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  health: () => req<HealthInfo>("/api/health"),

  sampleProfiles: () => req<SampleProfile[]>("/api/sample-profiles"),

  parsePdf: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch("/api/profile/parse-pdf", {
      method: "POST",
      headers: { "X-ReachMap-Session": getSessionId() },
      body: fd,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: "PDF parsing failed" }));
      throw new Error(err.detail || "PDF parsing failed");
    }
    return res.json() as Promise<{
      filename: string;
      cv_text: string;
      extracted: ExtractedFacts;
    }>;
  },

  createProfile: (payload: {
    cv_text: string;
    shipped_answer: string;
    interests_answer: string;
    target_locations?: string[];
    extracted?: ExtractedFacts;
  }) =>
    req<UserProfile>("/api/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  latestProfile: () => req<UserProfile | null>("/api/profile/latest"),

  updateProfileFacts: (profileId: string, extracted: ExtractedFacts) =>
    req<UserProfile>(`/api/profile/${profileId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(extracted),
    }),

  deleteProfile: (profileId: string) =>
    req<{ deleted: boolean; id: string }>(`/api/profile/${profileId}`, { method: "DELETE" }),

  deleteSessionData: () =>
    req<{
      deleted: boolean;
      profiles_deleted: number;
      drafts_deleted: number;
      outreach_deleted: number;
      saved_deleted: number;
    }>("/api/session", { method: "DELETE" }),

  rankMatches: (payload: {
    profile_id: string;
    search?: string;
    city?: string;
    stage?: string;
    sector?: string;
    remote_only?: boolean;
  }) =>
    req<MatchedStartup[]>("/api/matches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  toggleSave: (startupId: string, profileId: string) =>
    req<{ startup_id: string; saved: boolean }>(
      `/api/startups/${startupId}/save?profile_id=${encodeURIComponent(profileId)}`,
      { method: "POST" }
    ),

  emailResearchSample: () => req<EmailResearchSample>("/api/email/research-sample"),

  verifyEmailPattern: (
    founderName: string,
    domain: string,
    runLiveDns = true,
    probeSmtpRcpt = false
  ) =>
    req<EmailVerifyResult>("/api/email/verify-pattern", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        founder_name: founderName,
        domain,
        run_live_dns: runLiveDns,
        probe_smtp_rcpt: probeSmtpRcpt,
      }),
    }),

  generateDrafts: (payload: {
    profile_id: string;
    startup_ids: string[];
    angle: EmailAngle;
    use_ollama: boolean;
  }) =>
    req<EmailDraft[]>("/api/drafts/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listDrafts: (profileId?: string) =>
    req<EmailDraft[]>(
      profileId ? `/api/drafts?profile_id=${encodeURIComponent(profileId)}` : "/api/drafts"
    ),

  updateDraft: (draftId: string, payload: { subject: string; body: string; angle?: EmailAngle }) =>
    req<EmailDraft>(`/api/drafts/${draftId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteDraft: (draftId: string) =>
    req<{ deleted: boolean; id: string }>(`/api/drafts/${draftId}`, { method: "DELETE" }),

  sendTestEmail: (payload: {
    draft_id: string;
    test_recipient_email: string;
    mode: "simulated" | "smtp_self";
  }) =>
    req<OutreachItem>("/api/outreach/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listOutreach: (profileId?: string) =>
    req<OutreachItem[]>(
      profileId ? `/api/outreach?profile_id=${encodeURIComponent(profileId)}` : "/api/outreach"
    ),

  updateOutreach: (outreachId: string, payload: { status?: OutreachStatus; notes?: string }) =>
    req<OutreachItem>(`/api/outreach/${outreachId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  createFollowUp: (outreachId: string) =>
    req<EmailDraft>(`/api/outreach/${outreachId}/follow-up`, { method: "POST" }),
};
