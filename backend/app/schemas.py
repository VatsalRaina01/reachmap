"""Pydantic request and response schemas for ReachMap."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


EmailAngle = Literal["founder_chat", "builder_note", "role_pitch"]
OutreachStatus = Literal[
    "drafted",
    "test_sent",
    "replied",
    "chat_booked",
    "completed",
    "follow_up_due",
    "no_reply",
    "closed",
]


class HighlightedSpan(BaseModel):
    text: str
    category: str


class ExtractedFacts(BaseModel):
    name: str = ""
    location: str = ""
    education: list[str] = Field(default_factory=list)
    companies: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    highlighted_spans: list[HighlightedSpan] = Field(default_factory=list)


class UserProfileCreate(BaseModel):
    cv_text: str = ""
    shipped_answer: str = ""
    interests_answer: str = ""
    target_locations: list[str] = Field(default_factory=list)
    extracted: Optional[ExtractedFacts] = None


class UserProfile(BaseModel):
    id: str
    cv_text: str
    shipped_answer: str
    interests_answer: str
    extracted: ExtractedFacts
    created_at: str


class ExperienceItem(BaseModel):
    title: str
    org: str
    period: str
    location: str


class FounderInfo(BaseModel):
    name: str
    role: str
    co_founders: list[str] = Field(default_factory=list)
    education: str
    university_short: str
    past_companies: list[str] = Field(default_factory=list)
    bio: str
    interests: list[str] = Field(default_factory=list)
    email_pattern: str
    masked_email: str
    experience_timeline: list[ExperienceItem] = Field(default_factory=list)


class StartupRecord(BaseModel):
    id: str
    company: str
    domain: str
    website: str
    hq_city: str
    india_hubs: list[str] = Field(default_factory=list)
    remote_friendly: bool
    stage: str
    sector: str
    one_liner: str
    why_work_here: str
    tech_stack: list[str] = Field(default_factory=list)
    domain_tags: list[str] = Field(default_factory=list)
    recent_hook: str
    source_notes: str
    source_urls: list[str] = Field(default_factory=list)
    field_sources: dict[str, list[str]] = Field(default_factory=dict)
    field_checks: dict[str, str] = Field(default_factory=dict)
    last_checked: str = ""
    last_verified: str = ""
    founder: FounderInfo


class ScoreBreakdown(BaseModel):
    semantic_score: float
    lexical_bm25_score: float
    affinity_score: float
    rrf_combined: float


class MatchedStartup(BaseModel):
    rank: int
    match_score: int
    startup: StartupRecord
    connection_pills: list[str]
    shared_skills: list[str]
    shared_themes: list[str]
    match_reason: str
    score_note: str = "Pool-relative prototype rank index (56-97 across current startup pool; not a calibrated fit probability)"
    score_breakdown: ScoreBreakdown
    saved: bool = False


class MatchRequest(BaseModel):
    profile_id: str
    search: str = ""
    city: str = ""
    stage: str = ""
    sector: str = ""
    remote_only: bool = False


class GroundingReport(BaseModel):
    status: Literal["checks_passed", "warning"]
    check_label: str = "Token & Metric Check Passed"
    verified_claims: list[str] = Field(default_factory=list)
    unverified_claims: list[str] = Field(default_factory=list)
    checked_metrics: list[str] = Field(default_factory=list)
    unverified_metrics: list[str] = Field(default_factory=list)
    facts_used: list[str] = Field(default_factory=list)
    citations_used: list[str] = Field(default_factory=list)
    claim_provenance: list[dict[str, str]] = Field(default_factory=list)
    qualitative_caution: str = ""
    hook_sentence: str = ""
    ollama_attempted: bool = False
    fallback_reason: str = ""
    scope_note: str = (
        "Checks skill tokens, normalized number+unit claims, and name/startup mentions against parsed CV; "
        "does not verify narrative nuance, experience level, or qualitative founder/company claims."
    )
    notes: str = ""


class DraftCreateRequest(BaseModel):
    profile_id: str
    startup_ids: list[str] = Field(min_length=1, max_length=10)
    angle: EmailAngle = "founder_chat"
    use_ollama: bool = True

    @field_validator("startup_ids")
    @classmethod
    def deduplicate_startup_ids(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        deduped: list[str] = []
        for raw in value:
            sid = raw.strip()
            if sid and sid not in seen:
                seen.add(sid)
                deduped.append(sid)
        if not deduped:
            raise ValueError("Select at least one founder/startup.")
        return deduped


class DraftUpdateRequest(BaseModel):
    subject: str
    body: str
    angle: Optional[EmailAngle] = None
    profile_id: Optional[str] = None


class EmailDraft(BaseModel):
    id: str
    profile_id: str
    startup_id: str
    company: str
    founder_name: str
    founder_role: str
    masked_recipient: str
    angle: EmailAngle
    subject: str
    body: str
    generator_mode: str
    grounding: GroundingReport
    status: OutreachStatus = "drafted"
    created_at: str
    updated_at: str


class TestSendRequest(BaseModel):
    draft_id: str
    test_recipient_email: str = ""
    mode: Literal["simulated", "smtp_self"] = "simulated"


class OutreachItem(BaseModel):
    id: str
    draft_id: str
    startup_id: str
    company: str
    founder_name: str
    founder_role: str
    match_score: int
    channel: str
    recipient_display: str
    subject: str
    body: str
    status: OutreachStatus
    sent_at: Optional[str] = None
    days_since_sent: int = 0
    notes: str = ""
    eml_preview: str = ""


class OutreachUpdateRequest(BaseModel):
    status: Optional[OutreachStatus] = None
    notes: Optional[str] = None


class EmailCandidate(BaseModel):
    pattern: str
    masked_example: str
    confidence: str
    rationale: str


class EmailVerifyRequest(BaseModel):
    founder_name: str
    domain: str
    run_live_dns: bool = True
    probe_smtp_rcpt: bool = False


class CostTier(BaseModel):
    tier_name: str
    cost_per_1000_usd: str
    billing_basis: str = "Marginal / amortized estimate"
    implemented_in_reachmap: bool = False
    pipeline_steps: str
    accuracy_note: str
    source_url: str = ""
    source_accessed: str = "2026-12-06"


class LiveEmailDiscovery(BaseModel):
    source_kind: str
    source_url: str
    why_belongs: str
    masked_email: str
    disclosed_email: str = ""
    candidate_pattern: str
    evidence_tier: str
    deliverability_label: str = "Publicly disclosed; inbox not verified"
    fetched_at: str


class EmailVerifyResult(BaseModel):
    domain: str
    founder_name: str
    candidates: list[EmailCandidate]
    dns_checked: bool
    recipient_accepted: bool = False
    mx_valid: bool
    mx_hosts: list[str] = Field(default_factory=list)
    inferred_provider: str = "Unknown"
    has_spf: bool = False
    has_dmarc: bool = False
    catch_all_risk: str = "Moderate"
    catch_all_status: str = "untested"
    smtp_probe_note: str = ""
    discovery_status: str = "heuristic_only"
    actionable_email: str = ""
    actionable_kind: str = ""  # "public_disclosed" | "public_disclosed_personal" | "pattern_guess" | ""
    actionable_status: str = ""
    actionable_source_url: str = ""
    live_discoveries: list[LiveEmailDiscovery] = Field(default_factory=list)
    oss_research_note: str = ""
    discovery_sources: list[dict[str, str]] = Field(default_factory=list)
    public_contacts: list[str] = Field(default_factory=list)
    verification_scope: str = (
        "Domain mail readiness (MX/SPF/DMARC) checked; individual founder mailbox NOT probed or verified."
    )
    verification_note: str = ""
    cost_tiers: list[CostTier] = Field(default_factory=list)
