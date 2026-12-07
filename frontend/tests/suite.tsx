import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

import App from "../src/App";
import { EmailLabView } from "../src/components/EmailLabView";
import { MessagesView } from "../src/components/MessagesView";
import { OnboardingView } from "../src/components/OnboardingView";
import { PeopleView } from "../src/components/PeopleView";
import { ProfileDrawer } from "../src/components/ProfileDrawer";
import type { EmailDraft, MatchedStartup, UserProfile } from "../src/types";
import {
  fieldCheckStatusLabel,
  recentFocusLabel,
  summarizeCitations,
} from "../src/utils/citations";
import { parseTabFromHash, tabRequiresProfile, tabToHash } from "../src/utils/routing";

const sampleProfile: UserProfile = {
  id: "prof_test1",
  cv_text: "Aarav Mehta\nPython, TypeScript, React.js\nProjects\n- Built EvalFlow | Python, LLM Evals.",
  shipped_answer: "Built EvalFlow using Python and LLM Evals.",
  interests_answer: "AI evaluation startups in Bengaluru.",
  extracted: {
    name: "Aarav Mehta",
    location: "Bengaluru",
    education: ["B.E. CSE"],
    companies: ["FinScale Labs"],
    skills: ["Python", "TypeScript", "React.js", "LLM Evals"],
    projects: ["EvalFlow"],
    achievements: [],
    interests: ["AI Evaluation"],
    target_roles: ["AI Engineer"],
    preferred_locations: ["Bengaluru"],
    highlighted_spans: [],
  },
  created_at: "2026-12-06T00:00:00Z",
};

const fullMatchedMatch: MatchedStartup = {
  rank: 1,
  match_score: 96,
  startup: {
    id: "maxim-ai",
    company: "Maxim AI",
    domain: "getmaxim.ai",
    website: "https://www.getmaxim.ai",
    hq_city: "Bengaluru",
    india_hubs: ["Bengaluru"],
    remote_friendly: true,
    stage: "Seed",
    sector: "LLM Evaluation",
    one_liner: "Simulation and evals platform.",
    why_work_here: "Small Seed team.",
    tech_stack: ["Python", "TypeScript", "LLM Evals"],
    domain_tags: ["AI Evaluation"],
    recent_hook: "Launched Bifrost AI Gateway.",
    source_notes: "Elevation + Maxim blog",
    source_urls: ["https://www.getmaxim.ai"],
    field_sources: {
      founder: ["https://www.elevationcapital.com/portfolio/maxim"],
      stage_and_location: ["https://www.elevationcapital.com/portfolio/maxim"],
      product_and_stack: ["https://www.getmaxim.ai"],
      recent_hook: ["https://github.com/maximhq/bifrost"],
    },
    field_checks: {
      founder: "html_tokens_screened",
      stage_and_location: "html_tokens_screened",
      product_and_stack: "html_tokens_screened",
      recent_hook: "html_tokens_screened",
    },
    last_checked: "2026-12-06",
    last_verified: "4/4 fields: HTML tokens screened (Founder+Role co-located <=250ch; 2026-12-06)",
    founder: {
      name: "Vaibhavi Gangwar",
      role: "Co-Founder & CEO",
      co_founders: [],
      education: "IIT Delhi",
      university_short: "IIT Delhi",
      past_companies: ["Google"],
      bio: "Ex-Google PM",
      interests: ["LLM Evaluation"],
      email_pattern: "{first}@{domain}",
      masked_email: "v***@getmaxim.ai",
      experience_timeline: [],
    },
  },
  connection_pills: ["Python", "AI Evaluation", "Bengaluru"],
  shared_skills: ["Python"],
  shared_themes: ["AI Evaluation"],
  match_reason: "CV/project stack: Python",
  score_note: "Pool-relative prototype rank index (56-97 across current startup pool)",
  score_breakdown: {
    semantic_score: 0.61,
    lexical_bm25_score: 1.0,
    affinity_score: 1.0,
    rrf_combined: 0.04,
  },
  saved: false,
};

const partialMatchedMatch: MatchedStartup = {
  ...fullMatchedMatch,
  rank: 2,
  match_score: 88,
  startup: {
    ...fullMatchedMatch.startup,
    id: "appsmith",
    company: "Appsmith",
    field_checks: {
      founder: "http_ok_token_not_found",
      stage_and_location: "http_ok_token_not_found",
      product_and_stack: "html_tokens_screened",
      recent_hook: "http_ok_partial_match",
    },
  },
};

const uncitedMatch: MatchedStartup = {
  ...fullMatchedMatch,
  rank: 3,
  match_score: 71,
  startup: {
    ...fullMatchedMatch.startup,
    id: "last9",
    company: "Last9",
    field_sources: {},
    field_checks: {},
    last_verified: "URL reachability checked 2026-12-06 (claims unmapped)",
  },
};

const sampleDraft: EmailDraft = {
  id: "drf_1",
  profile_id: "prof_test1",
  startup_id: "maxim-ai",
  company: "Maxim AI",
  founder_name: "Vaibhavi Gangwar",
  founder_role: "Co-Founder & CEO",
  masked_recipient: "v***@getmaxim.ai",
  angle: "founder_chat",
  subject: "Quick note from a Bengaluru builder",
  body: "Hi Vaibhavi,\n\nI'm Aarav Mehta. Looking at Maxim AI's public work in LLM evaluation, I noticed overlap with Python.",
  generator_mode: "grounded-nlg",
  grounding: {
    status: "checks_passed",
    check_label: "Token & Metric Check Passed",
    verified_claims: ["Python", "Name: Aarav Mehta", "Startup: Maxim AI"],
    unverified_claims: [],
    checked_metrics: [],
    unverified_metrics: [],
    facts_used: [
      "Founder: Vaibhavi Gangwar (Co-Founder & CEO)",
      "Company: Maxim AI (LLM Evaluation, Bengaluru)",
    ],
    citations_used: ["https://www.elevationcapital.com/portfolio/maxim"],
    claim_provenance: [
      {
        field: "founder",
        claim: "Vaibhavi Gangwar (Co-Founder & CEO)",
        status: "html_tokens_screened",
        status_label: "HTML tokens screened",
        url: "https://www.elevationcapital.com/portfolio/maxim",
      },
      {
        field: "product_and_stack",
        claim: "Maxim AI — Simulation and evals platform.",
        status: "html_tokens_screened",
        status_label: "HTML tokens screened",
        url: "https://www.getmaxim.ai",
      },
    ],
    qualitative_caution:
      "Automated HTML token screening passed across founder, product_and_stack; screening is keyword co-occurrence only—verify qualitative claims manually.",
    hook_sentence: "Looking at Maxim AI's public work in LLM evaluation, I noticed overlap with Python.",
    scope_note:
      "Checks skill tokens, normalized number+unit claims, and name/startup mentions against parsed CV.",
    notes: "Recognized skill tokens matched parsed input.",
  },
  status: "drafted",
  created_at: "2026-12-06T00:00:00Z",
  updated_at: "2026-12-06T00:00:00Z",
};

const partialProvenanceDraft: EmailDraft = {
  ...sampleDraft,
  id: "drf_partial",
  startup_id: "appsmith",
  company: "Appsmith",
  grounding: {
    ...sampleDraft.grounding,
    claim_provenance: [
      {
        field: "founder",
        claim: "Abhishek Nayak (Co-Founder & CEO)",
        status: "http_ok_token_not_found",
        status_label: "Link only",
        url: "https://www.appsmith.com",
      },
      {
        field: "product_and_stack",
        claim: "Appsmith — Open-source internal tools.",
        status: "html_tokens_screened",
        status_label: "HTML tokens screened",
        url: "https://www.appsmith.com",
      },
    ],
    qualitative_caution:
      "Unconfirmed company fields referenced: founder (Link only). Open linked sources to verify facts.",
  },
};

export async function runSuiteTests(
  test: (name: string, fn: () => void | Promise<void>) => void,
  assert: typeof import("node:assert/strict").default
) {
  test("routing helpers map hash URLs cleanly and distinguish profile-gated tabs", () => {
    assert.equal(parseTabFromHash("#/people"), "people");
    assert.equal(parseTabFromHash("#/messages/"), "messages");
    assert.equal(parseTabFromHash("#/unknown"), null);
    assert.equal(tabToHash("email_lab"), "#/email-lab");
    assert.equal(tabRequiresProfile("onboarding"), false);
    assert.equal(tabRequiresProfile("email_lab"), false);
    assert.equal(tabRequiresProfile("people"), true);
    assert.equal(tabRequiresProfile("messages"), true);
  });

  test("citations helpers avoid overstating 'Verified' and gate recentFocusLabel on HTML screening", () => {
    const full = summarizeCitations(fullMatchedMatch.startup);
    assert.equal(full.tone, "blue");
    assert.equal(full.shortBadgeText, "4/4 Screened");
    assert.equal(full.founderLabel, "Founder+Role Co-Located");
    assert.ok(!/Verified/i.test(full.badgeText), "Badge must not say 'Verified'");
    assert.ok(!/Verified/i.test(full.shortBadgeText), "Short badge must not say 'Verified'");
    assert.equal(recentFocusLabel(fullMatchedMatch.startup).matched, true);
    assert.match(recentFocusLabel(fullMatchedMatch.startup).label, /HTML passage screened/);

    const partial = summarizeCitations(partialMatchedMatch.startup);
    assert.equal(partial.tone, "amber");
    assert.equal(partial.shortBadgeText, "1/4 Screened");
    assert.equal(partial.founderStatus, "link_only");
    assert.equal(partial.founderLabel, "Founder Link Only");
    assert.equal(recentFocusLabel(partialMatchedMatch.startup).matched, false);
    assert.match(recentFocusLabel(partialMatchedMatch.startup).label, /HTML screening incomplete/);

    const none = summarizeCitations(uncitedMatch.startup);
    assert.equal(none.tone, "slate");
    assert.equal(none.shortBadgeText, "URL-only");
    assert.equal(recentFocusLabel(uncitedMatch.startup).matched, false);

    assert.equal(fieldCheckStatusLabel("html_tokens_screened").text, "HTML tokens screened");
    assert.equal(fieldCheckStatusLabel("html_keywords_matched").text, "HTML tokens screened");
    assert.equal(fieldCheckStatusLabel("http_ok_partial_match").text, "Partial HTML tokens");
    assert.equal(fieldCheckStatusLabel("http_ok_token_not_found").text, "Link only");
  });

  test("OnboardingView renders keyboard-accessible upload button and Delete My Data control", () => {
    const html = renderToStaticMarkup(
      React.createElement(OnboardingView, {
        samples: [],
        startupsCount: 70,
        currentProfile: sampleProfile,
        publicDemoMode: true,
        profileTtlHours: 24,
        onProfileReady: () => {},
        onSessionDeleted: async () => {},
      })
    );
    assert.match(html, /<button[^>]*type="button"[^>]*aria-label="Upload PDF resume or drop file here"/);
    assert.match(html, /Delete My Data/);
    assert.match(html, /Curated Outreach Studio/);
    assert.match(html, /not user authentication/);
    assert.match(html, /zero independent human validation yet/);
  });

  test("PeopleView consistently uses Pool labels, non-overstated screening badges, and Ollama toggle", () => {
    const html = renderToStaticMarkup(
      React.createElement(PeopleView, {
        matches: [fullMatchedMatch, partialMatchedMatch, uncitedMatch],
        loading: false,
        savedOnly: false,
        draftsCount: 1,
        ollamaReachable: false,
        ollamaModel: "mistral:latest",
        useOllama: false,
        onToggleOllama: () => {},
        onInspectStartup: () => {},
        onToggleSave: () => {},
        onGenerateDrafts: async () => {},
        onViewDrafts: () => {},
      })
    );
    assert.ok(!/>Score \d+</.test(html), "Must not use opaque 'Score N' label");
    assert.ok(!/4\/4 Verified/.test(html), "Must not claim '4/4 Verified'");
    assert.match(html, /Pool 96/);
    assert.match(html, /4\/4 Screened/);
    assert.match(html, /1\/4 Screened/);
    assert.match(html, /URL-only/);
    assert.match(html, /Deterministic template mode \(grounded-nlg · no live LLM\)/);
    assert.match(html, /Start Template Drafts/);
    assert.match(html, /aria-label="Inspect Vaibhavi Gangwar at Maxim AI"/);

    const htmlOllama = renderToStaticMarkup(
      React.createElement(PeopleView, {
        matches: [fullMatchedMatch],
        loading: false,
        savedOnly: false,
        draftsCount: 0,
        ollamaReachable: true,
        ollamaModel: "mistral:latest",
        useOllama: true,
        onToggleOllama: () => {},
        onInspectStartup: () => {},
        onToggleSave: () => {},
        onGenerateDrafts: async () => {},
        onViewDrafts: () => {},
      })
    );
    assert.match(htmlOllama, /Local Ollama \(mistral:latest · experimental\)/);
  });

  test("MessagesView honors shared useOllama state, claim provenance pills, and fallback telemetry", () => {
    const html = renderToStaticMarkup(
      React.createElement(MessagesView, {
        profileId: sampleProfile.id,
        ollamaReachable: true,
        ollamaModel: "mistral:latest",
        useOllama: true,
        onToggleOllama: () => {},
        smtpSelfEnabled: false,
        publicDemoMode: true,
        selectedDraftId: sampleDraft.id,
        drafts: [sampleDraft],
        outreach: [],
        matches: [fullMatchedMatch],
        onRefreshData: async () => {},
        onGoToPeople: () => {},
        onGoToTracker: () => {},
      })
    );
    assert.match(html, /Token &amp; Metric Check Passed/);
    assert.match(html, /Deterministic Template \(grounded-nlg\)/);
    assert.match(html, /Startup \/ Founder Facts &amp; Citations Referenced/);
    assert.match(html, /HTML tokens screened/);
    assert.match(html, /elevationcapital\.com\/portfolio\/maxim/);
    assert.match(html, /<input[^>]*type="checkbox"[^>]*checked=""/);

    const fallbackDraft: EmailDraft = {
      ...partialProvenanceDraft,
      grounding: {
        ...partialProvenanceDraft.grounding,
        ollama_attempted: true,
        fallback_reason: "timeout_exceeded",
      },
    };
    const partialHtml = renderToStaticMarkup(
      React.createElement(MessagesView, {
        profileId: sampleProfile.id,
        ollamaReachable: true,
        ollamaModel: "mistral:latest",
        useOllama: true,
        onToggleOllama: () => {},
        smtpSelfEnabled: false,
        publicDemoMode: true,
        selectedDraftId: fallbackDraft.id,
        drafts: [fallbackDraft],
        outreach: [],
        matches: [partialMatchedMatch],
        onRefreshData: async () => {},
        onGoToPeople: () => {},
        onGoToTracker: () => {},
      })
    );
    assert.match(partialHtml, /Link only/);
    assert.match(partialHtml, /Unconfirmed company fields referenced: founder \(Link only\)/);
    assert.match(partialHtml, /Ollama fallback telemetry:/);
    assert.match(partialHtml, /timeout_exceeded/);
  });

  test("EmailLabView exposes safe SMTP canary option, 4-bucket coverage map, and direct cost summary", () => {
    const html = renderToStaticMarkup(React.createElement(EmailLabView));
    assert.match(html, /OSS Authorship &amp; Non-Sending SMTP Canary Lab/);
    assert.match(html, /Discovery &amp; Verification Coverage \(70 Curated Indian Startups\)/);
    assert.match(html, /1\. Publicly Found \(24\/70 OSS \+ Site\)/);
    assert.match(html, /Direct Summary: Cost per 1,000 Founders/);
    assert.match(html, /Pattern-Based Guess/);
    assert.match(html, /3\. Non-OSS Curated \(46\/70 Site \+ DNS Only\)/);
    assert.match(html, /even offline SMTP 250 never proves delivery/);
    assert.match(html, /Safe SMTP canary probe/);
    assert.match(html, /truefoundry\.com/);
    assert.match(html, /devrev\.ai/);
    assert.match(html, /cashfree\.com/);
    assert.match(html, /zoho\.com/);
    assert.match(html, /keploy\.io/);
    assert.match(html, /raga\.ai/);
    assert.ok(!/Mailbox Verified/i.test(html), "Must not overstate RCPT acceptance as Mailbox Verified");
  });

  test("ProfileDrawer includes modal dialog semantics, close label, partial token chips, and footer status", () => {
    const html = renderToStaticMarkup(
      React.createElement(ProfileDrawer, {
        match: partialMatchedMatch,
        ollamaReachable: false,
        ollamaModel: "mistral:latest",
        useOllama: false,
        onToggleOllama: () => {},
        onClose: () => {},
        onDraftSingle: async () => {},
      })
    );
    assert.match(html, /role="dialog"/);
    assert.match(html, /aria-modal="true"/);
    assert.match(html, /aria-labelledby="drawer-founder-heading"/);
    assert.match(html, /aria-label="Close founder drawer"/);
    assert.match(html, /Automated Screening: 1\/4 Passed \(4 Linked · Founder Link Only\)/);
    assert.match(html, /1\/4 field checks in Sources &amp; Audit/);
    assert.match(html, /Founder Link Only/);
    assert.match(html, /Partial HTML tokens/);
    assert.match(html, /Unverified bio note · omitted from ranking &amp; drafts/);
    assert.match(html, /Template mode/);
  });

  test("App renders header status and 4 destination steps without fake 5. Delete Data step", () => {
    const html = renderToStaticMarkup(React.createElement(App));
    assert.match(html, /Connecting to backend\.\.\./);
    assert.match(html, /Primary workflow steps/);
    assert.match(html, /1\. Sample \/ CV/);
    assert.match(html, /4\. Outbox &amp; Pipeline/);
    assert.ok(!/5\. Delete Data/.test(html), "Must not include fake step 5 in nav sequence");
  });
}
