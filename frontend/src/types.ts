export type EmailAngle = "founder_chat" | "builder_note" | "role_pitch";

export type OutreachStatus =
  | "drafted"
  | "test_sent"
  | "replied"
  | "chat_booked"
  | "completed"
  | "follow_up_due"
  | "no_reply"
  | "closed";

export interface HighlightedSpan {
  text: string;
  category: string;
}

export interface ExtractedFacts {
  name: string;
  location: string;
  education: string[];
  companies: string[];
  skills: string[];
  projects: string[];
  achievements: string[];
  interests: string[];
  target_roles: string[];
  preferred_locations: string[];
  highlighted_spans: HighlightedSpan[];
}

export interface UserProfile {
  id: string;
  cv_text: string;
  shipped_answer: string;
  interests_answer: string;
  extracted: ExtractedFacts;
  created_at: string;
}

export interface SampleProfile {
  id: string;
  label: string;
  description: string;
  cv_text: string;
  shipped_answer: string;
  interests_answer: string;
}

export interface ExperienceItem {
  title: string;
  org: string;
  period: string;
  location: string;
}

export interface FounderInfo {
  name: string;
  role: string;
  co_founders: string[];
  education: string;
  university_short: string;
  past_companies: string[];
  bio: string;
  interests: string[];
  email_pattern: string;
  masked_email: string;
  experience_timeline: ExperienceItem[];
}

export interface StartupRecord {
  id: string;
  company: string;
  domain: string;
  website: string;
  hq_city: string;
  india_hubs: string[];
  remote_friendly: boolean;
  stage: string;
  sector: string;
  one_liner: string;
  why_work_here: string;
  tech_stack: string[];
  domain_tags: string[];
  recent_hook: string;
  source_notes: string;
  source_urls: string[];
  field_sources?: Record<string, string[]>;
  field_checks?: Record<string, string>;
  last_checked?: string;
  last_verified: string;
  founder: FounderInfo;
}

export interface ScoreBreakdown {
  semantic_score: number;
  lexical_bm25_score: number;
  affinity_score: number;
  rrf_combined: number;
}

export interface MatchedStartup {
  rank: number;
  match_score: number;
  startup: StartupRecord;
  connection_pills: string[];
  shared_skills: string[];
  shared_themes: string[];
  match_reason: string;
  score_note: string;
  score_breakdown: ScoreBreakdown;
  saved: boolean;
}

export interface GroundingReport {
  status: "checks_passed" | "warning";
  check_label?: string;
  verified_claims: string[];
  unverified_claims: string[];
  checked_metrics: string[];
  unverified_metrics: string[];
  facts_used?: string[];
  citations_used?: string[];
  claim_provenance?: {
    field: string;
    claim: string;
    status: string;
    status_label: string;
    url?: string;
  }[];
  qualitative_caution?: string;
  hook_sentence: string;
  ollama_attempted?: boolean;
  fallback_reason?: string;
  scope_note: string;
  notes: string;
}

export interface EmailDraft {
  id: string;
  profile_id: string;
  startup_id: string;
  company: string;
  founder_name: string;
  founder_role: string;
  masked_recipient: string;
  angle: EmailAngle;
  subject: string;
  body: string;
  generator_mode: string;
  grounding: GroundingReport;
  status: OutreachStatus;
  created_at: string;
  updated_at: string;
}

export interface OutreachItem {
  id: string;
  draft_id: string;
  startup_id: string;
  company: string;
  founder_name: string;
  founder_role: string;
  match_score: number;
  channel: string;
  recipient_display: string;
  subject: string;
  body: string;
  status: OutreachStatus;
  sent_at?: string;
  days_since_sent: number;
  notes: string;
  eml_preview: string;
}

export interface EmailCandidate {
  pattern: string;
  masked_example: string;
  confidence: string;
  rationale: string;
}

export interface CostTier {
  tier_name: string;
  cost_per_1000_usd: string;
  billing_basis: string;
  implemented_in_reachmap: boolean;
  pipeline_steps: string;
  accuracy_note: string;
  source_url: string;
  source_accessed: string;
}

export interface LiveEmailDiscovery {
  source_kind: string;
  source_url: string;
  why_belongs: string;
  masked_email: string;
  disclosed_email?: string;
  candidate_pattern: string;
  evidence_tier: string;
  deliverability_label?: string;
  fetched_at: string;
}

export interface EmailVerifyResult {
  domain: string;
  founder_name: string;
  candidates: EmailCandidate[];
  dns_checked: boolean;
  recipient_accepted: boolean;
  mx_valid: boolean;
  mx_hosts: string[];
  inferred_provider: string;
  has_spf: boolean;
  has_dmarc: boolean;
  catch_all_risk: string;
  catch_all_status?: string;
  smtp_probe_note?: string;
  discovery_status?: string;
  actionable_email?: string;
  actionable_kind?: "public_disclosed" | "public_disclosed_personal" | "pattern_guess" | string;
  actionable_status?: string;
  actionable_source_url?: string;
  live_discoveries?: LiveEmailDiscovery[];
  oss_research_note?: string;
  discovery_sources?: {
    channel: string;
    identity_url: string;
    discovery_url: string;
    masked_email: string;
    status: string;
    notes: string;
  }[];
  public_contacts: string[];
  verification_scope: string;
  verification_note: string;
  cost_tiers: CostTier[];
}

export interface EmailResearchRecord {
  startup_id: string;
  company: string;
  domain: string;
  founder_name: string;
  founder_role: string;
  founder_identity_url: string;
  email_discovery_url: string;
  discovery_channel: string;
  disclosure_type: string;
  masked_email: string;
  verified_format_convention: string;
  verification_method: string;
  canary_smtp_code: number | null;
  negative_format_tested: string;
  target_smtp_code: number | null;
  catch_all: boolean | null;
  recipient_accepted: boolean;
  status: string;
  notes: string;
}

export interface DataScopeStats {
  total_startups: number;
  records_with_field_sources: number;
  all_four_fields_screened: number;
  founder_role_colocated: number;
  records_url_only: number;
  human_reviewed_count: number;
  city_counts?: Record<string, number>;
  bengaluru_share_pct?: number;
  oss_indexed_count: number;
  oss_indexed_domains: string[];
  live_site_discovery_domains_count?: number;
  pattern_dns_only_count: number;
}

export interface EmailResearchSample {
  researched_at: string;
  methodology: string;
  safety_policy: string;
  summary: {
    startups_investigated?: number;
    oss_or_public_disclosed_corporate_addresses?: number;
    public_personal_oss_disclosed?: number;
    non_catch_all_domains_confirmed?: number;
    catch_all_domains_confirmed?: number;
    smtp_non_catch_all_accepted_founders?: number;
    avg_manual_research_minutes_per_founder?: number;
    automated_probe_seconds_per_domain?: number;
  };
  live_oss_coverage?: {
    oss_indexed_domains: string[];
    oss_indexed_count: number;
    curated_startups_count: number;
    live_site_discovery_domains_count?: number;
  };
  records: EmailResearchRecord[];
}

export interface HealthInfo {
  status: string;
  deployed_commit?: string;
  startups_count: number;
  embedding_mode: string;
  ollama_reachable: boolean;
  ollama_experimental?: boolean;
  ollama_status_note?: string;
  ollama_model: string;
  public_demo_mode?: boolean;
  smtp_self_enabled?: boolean;
  profile_ttl_hours?: number;
  data_scope?: DataScopeStats;
}
