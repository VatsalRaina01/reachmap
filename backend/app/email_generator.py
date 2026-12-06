"""Dual-mode cold email generator (Ollama open-source LLM or grounded NLG) + CV claim verifier."""

from __future__ import annotations

import re
import uuid
import httpx

from .cv_parser import extract_skills
from .db import utc_now_iso
from .schemas import (
    EmailAngle,
    EmailDraft,
    GroundingReport,
    MatchedStartup,
    StartupRecord,
    UserProfile,
)


def _smart_lower(phrase: str) -> str:
    """Lowercase prose while preserving acronyms like AI, API, CRM, LLM, SaaS."""
    acronyms = {"AI", "API", "APIs", "CRM", "LLM", "LLMs", "LLMOps", "NLP", "ML", "SDK", "SDKs", "CX", "B2B", "D2C", "OSS", "UI"}
    words = phrase.split()
    out: list[str] = []
    for w in words:
        bare = w.strip(",.;:()&")
        if bare in acronyms or (len(bare) >= 2 and bare.isupper()):
            out.append(w)
        else:
            out.append(w.lower())
    return " ".join(out)


def _format_proof_clause(proof: str) -> str:
    """Format proof point cleanly after 'On my end, ' or 'For context, '."""
    if not proof:
        return "I've been shipping full-stack and AI projects end-to-end."
    if proof.startswith(("I ", "I'", "I’")):
        return proof
    # Preserve acronyms like AI, LLM, API, RAG, ML at start of clause
    if len(proof) >= 2 and proof[0].isupper() and proof[1].isupper():
        return f"I built {proof}"
    if proof[0].isupper():
        return proof[0].lower() + proof[1:]
    return proof


def _pick_relevant_project(profile: UserProfile, startup: StartupRecord) -> str:
    """Select the single most relevant shipped project or internship line from user's CV."""
    stack_low = {t.lower() for t in startup.tech_stack + startup.domain_tags}
    raw_lines = [ln.strip() for ln in profile.cv_text.splitlines() if ln.strip()]

    # Merge wrapped PDF continuation lines (where a line doesn't end in sentence punctuation
    # and the next line begins with a lowercase letter) before filtering.
    merged_lines: list[str] = []
    for raw in raw_lines:
        if (
            merged_lines
            and not raw.startswith(("–", "-", "*", "•"))
            and raw[0].islower()
            and not merged_lines[-1].endswith((".", "!", "?"))
        ):
            merged_lines[-1] = f"{merged_lines[-1]} {raw}"
        else:
            merged_lines.append(raw)

    candidate_lines: list[tuple[int, str]] = []
    section = "other"
    in_skills = False
    for raw in merged_lines:
        low = raw.lower()
        header_key = low.rstrip(":").strip()
        if header_key in {"technical skills", "skills"}:
            in_skills = True
            section = "skills"
            continue
        if header_key in {"projects", "key engineering projects"}:
            in_skills = False
            section = "projects"
            continue
        if header_key in {"experience", "work experience", "internships", "employment", "open source", "open-source contributions"}:
            in_skills = False
            section = "experience"
            continue
        if header_key in {"education", "achievements", "academic milestones & accomplishments"}:
            in_skills = False
            section = "other"
            continue
        if in_skills:
            continue
        if low.startswith((
            "skills:", "programming languages:", "full stack & web", "ai, ml &",
            "databases & infrastructure:", "education:", "achievements:", "linkedin", "github",
        )):
            continue
        cleaned = re.sub(r"^[\-\*\u2022\u2013\s]+", "", raw).strip()
        if len(cleaned) < 28 or cleaned[0].islower():
            continue
        # Skip pure job-title/header lines that lack deliverables unless piped with stack
        if section == "experience" and not raw.startswith(("-", "*", "•", "–")) and "|" not in cleaned and ":" not in cleaned:
            continue
        priority = 2 if section == "projects" else (1 if section == "experience" else 0)
        candidate_lines.append((priority, cleaned))

    best_line = ""
    best_score = (-1, -1)
    for priority, ln in candidate_lines:
        low = ln.lower()
        hits = sum(1 for kw in stack_low if kw in low)
        if hits > 0 and (hits, priority) > best_score:
            best_score = (hits, priority)
            best_line = ln

    if best_line and best_score[0] > 0:
        if "|" in best_line:
            title, stack = best_line.split("|", 1)
            return f"I built {title.strip()} ({stack.strip()})."
        clean = best_line.split("—")[0].strip()
        if len(clean) > 155:
            clean = clean[:152].rsplit(" ", 1)[0].rstrip(",;:") + "."
        if not clean.startswith(("I ", "I'")) and clean.split(" ", 1)[0].endswith("ed"):
            clean = f"I {clean[0].lower()}{clean[1:]}"
        return clean
    if profile.shipped_answer.strip():
        first_sent = profile.shipped_answer.strip().split(".")[0].strip()
        return first_sent[:150] + ("." if not first_sent.endswith(".") else "")
    if profile.extracted.projects:
        return f"I recently built {profile.extracted.projects[0]}."
    return "I've been shipping full-stack and AI projects end-to-end."


def _build_hook_sentence(profile: UserProfile, match: MatchedStartup) -> str:
    """Construct a neutral overlap sentence anchored to CV/project evidence or stated interests."""
    s = match.startup
    shared = match.shared_skills[:3]
    themes = match.shared_themes[:2]
    sector_label = _smart_lower(s.sector)

    if shared and themes:
        return (
            f"Looking at {s.company}'s public work in {sector_label}, I noticed stack overlap "
            f"with {', '.join(shared[:2])} in my projects and an interest in {_smart_lower(themes[0])}."
        )
    if shared:
        return (
            f"I saw that {s.company}'s public stack includes {', '.join(shared)}—which aligns "
            f"with the tools used in my CV projects."
        )
    if s.hq_city and profile.extracted.location and s.hq_city.lower() == profile.extracted.location.lower():
        return (
            f"As a builder based in {s.hq_city}, I noticed {s.company}'s work in {sector_label} "
            f"while researching Indian engineering teams."
        )
    return f"Looking at what {s.company} is building in {sector_label}, I wanted to reach out."


METRIC_CLAIM_RE = re.compile(
    r"(?<!\w)(?:"
    r"\d+(?:\.\d+)?%|"
    r"\d+(?:,\d{3})+|"
    r"\d+(?:\.\d+)?[kKmM]\+?|"
    r"PR\s*#\d+|"
    r"CGPA\s*\d+(?:\.\d+)?|"
    r"AIR\s*\d+|"
    r"\d+\+?\s*(?:years?|yrs?|months?|mos?)"
    r")(?!\w)",
    re.IGNORECASE,
)

BENIGN_CTA_NUMBERS = {"15 minutes", "15-minute", "15 min", "20-minute", "20 minutes", "10 minutes"}


def _extract_metric_claims(text: str) -> list[str]:
    found: list[str] = []
    for m in METRIC_CLAIM_RE.finditer(text):
        token = re.sub(r"\s+", " ", m.group(0)).strip()
        if token.lower() in BENIGN_CTA_NUMBERS:
            continue
        if token not in found:
            found.append(token)
    return found


def _metric_matches_source(metric: str, source_norm: str) -> bool:
    """Verify numeric/unit claims strictly so isolated digits (e.g. '4' in '2024') never pass as '4 years'."""
    m_low = re.sub(r"\s+", " ", metric.strip().lower())
    if re.search(rf"(?<![a-z0-9]){re.escape(m_low)}(?![a-z0-9])", source_norm):
        return True

    pct_m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", m_low)
    if pct_m:
        num = re.escape(pct_m.group(1))
        return bool(re.search(rf"(?<!\w){num}\s*%", source_norm))

    dur_m = re.fullmatch(r"(\d+\+?)\s*(years?|yrs?|months?|mos?)", m_low)
    if dur_m:
        num = re.escape(dur_m.group(1).rstrip("+"))
        unit_head = dur_m.group(2)[0]  # 'y' or 'm'
        unit_pat = r"(?:years?|yrs?)" if unit_head == "y" else r"(?:months?|mos?)"
        return bool(re.search(rf"(?<!\w){num}\+?\s*{unit_pat}(?!\w)", source_norm))

    pr_m = re.fullmatch(r"pr\s*#?(\d+)", m_low)
    if pr_m:
        num = re.escape(pr_m.group(1))
        return bool(re.search(rf"(?<!\w)(?:pr\s*#?|#){num}(?!\w)", source_norm))

    air_m = re.fullmatch(r"air\s*(\d+)", m_low)
    if air_m:
        num = re.escape(air_m.group(1))
        return bool(re.search(rf"(?<!\w)air\s*#?{num}(?!\w)", source_norm))

    cgpa_m = re.fullmatch(r"cgpa\s*(\d+(?:\.\d+)?)", m_low)
    if cgpa_m:
        num = re.escape(cgpa_m.group(1))
        return bool(re.search(rf"(?<!\w)cgpa\s*[:\-]?\s*{num}(?!\w)", source_norm))

    return False


PASSING_FIELD_STATUSES = {"html_tokens_screened", "html_keywords_matched", "content_matched"}

_FIELD_STATUS_LABELS = {
    "html_tokens_screened": "HTML tokens screened",
    "html_keywords_matched": "HTML tokens screened",
    "content_matched": "HTML tokens screened",
    "http_ok_partial_match": "Partial HTML tokens",
    "http_ok_token_not_found": "Link only (tokens missing)",
    "url_unreachable": "URL unreachable",
}


def _has_passing_field_check(startup: StartupRecord, field: str) -> bool:
    """Return True only if a field has linked URL(s) AND passed stripped-HTML screening checks."""
    return bool(
        (startup.field_sources or {}).get(field)
        and (startup.field_checks or {}).get(field) in PASSING_FIELD_STATUSES
    )


def _collect_startup_provenance(
    startup: StartupRecord,
    body: str,
) -> tuple[list[str], list[str], list[dict[str, str]], str]:
    """Summarize startup/founder facts used, per-claim screening status, and field-specific cautions."""
    field_sources = startup.field_sources or {}
    field_checks = startup.field_checks or {}
    hook_phrase = startup.recent_hook.rstrip(".").lower()
    used_recent_hook = bool(hook_phrase and hook_phrase in body.lower())

    field_claims: list[tuple[str, str]] = [
        ("founder", f"Founder: {startup.founder.name} ({startup.founder.role})"),
        ("product_and_stack", f"Product / sector: {startup.company} ({startup.sector})"),
        ("stage_and_location", f"Stage & city: {startup.stage}, {startup.hq_city}"),
    ]
    if used_recent_hook:
        field_claims.append(("recent_hook", f"Recent focus: {startup.recent_hook}"))

    facts_used = [claim for _, claim in field_claims]
    citations_used: list[str] = []
    claim_provenance: list[dict[str, str]] = []
    unconfirmed_fields: list[str] = []

    for field, claim in field_claims:
        urls = field_sources.get(field, [])
        for u in urls:
            if u not in citations_used:
                citations_used.append(u)
        if not urls:
            status = "unmapped"
            status_label = "Unmapped (static note)"
            unconfirmed_fields.append(field)
        else:
            status = field_checks.get(field) or "http_ok_token_not_found"
            status_label = _FIELD_STATUS_LABELS.get(status, "Link only (unscreened)")
            if status not in PASSING_FIELD_STATUSES:
                unconfirmed_fields.append(field)
        claim_provenance.append(
            {
                "field": field,
                "claim": claim,
                "status": status,
                "status_label": status_label,
                "url": urls[0] if urls else "",
            }
        )

    if not field_sources:
        caution = (
            "Company/founder facts are curated static notes (URL reachability checked only; claims unmapped). "
            "Token/metric checks do not verify qualitative founder or company prose."
        )
    elif unconfirmed_fields:
        caution = (
            f"Unconfirmed or partial screening for: {', '.join(unconfirmed_fields)} — "
            "review those linked sources manually before sending. Token/metric checks do not verify qualitative prose."
        )
    else:
        caution = (
            "Automated HTML token screening passed across founder, product_and_stack, stage_and_location"
            + (", and recent_hook" if used_recent_hook else "")
            + "; screening is keyword co-occurrence only—verify qualitative claims manually."
        )

    return facts_used, citations_used, claim_provenance, caution


def verify_draft_grounding(
    subject: str,
    body: str,
    profile: UserProfile,
    startup: StartupRecord,
    hook_sentence: str = "",
    ollama_attempted: bool = False,
    fallback_reason: str = "",
) -> GroundingReport:
    """Check skill tokens, bound numeric/unit claims, and name/startup mentions against parsed CV."""
    body_without_hook = body.replace(hook_sentence, "") if hook_sentence else body
    combined_draft = f"{subject}\n{body_without_hook}"
    mentioned_skills = extract_skills(combined_draft)

    source_text = f"{profile.cv_text}\n{profile.shipped_answer}\n{profile.interests_answer}"
    candidate_skills = {s.lower() for s in profile.extracted.skills}
    candidate_skills.update(s.lower() for s in extract_skills(source_text))

    verified: list[str] = []
    unverified: list[str] = []
    for sk in mentioned_skills:
        if sk.lower() in candidate_skills:
            verified.append(sk)
        else:
            unverified.append(sk)

    if hook_sentence:
        hook_allowed = (
            candidate_skills
            | {t.lower() for t in startup.tech_stack + startup.domain_tags}
            | {s.lower() for s in extract_skills(startup.sector)}
        )
        for sk in extract_skills(hook_sentence):
            if sk.lower() in hook_allowed and sk not in verified:
                verified.append(sk)
            elif sk.lower() not in hook_allowed and sk not in unverified:
                unverified.append(sk)

    # Check ALL draft numeric claims strictly against candidate CV/answers text
    candidate_source_norm = re.sub(r"\s+", " ", source_text).lower()
    draft_metrics_candidate = _extract_metric_claims(f"{subject}\n{body}")
    checked_metrics: list[str] = []
    unverified_metrics: list[str] = []
    for metric in draft_metrics_candidate:
        if _metric_matches_source(metric, candidate_source_norm):
            checked_metrics.append(metric)
        else:
            unverified_metrics.append(metric)

    if profile.extracted.name and profile.extracted.name.split()[0].lower() in body.lower():
        verified.append(f"Name: {profile.extracted.name}")
    if startup.company.lower() in f"{subject}\n{body}".lower():
        verified.append(f"Startup: {startup.company}")

    all_issues = unverified + unverified_metrics
    status = "warning" if all_issues else "checks_passed"
    check_label = "Token & Metric Check Warning" if all_issues else "Token & Metric Check Passed"
    facts_used, citations_used, claim_provenance, qualitative_caution = _collect_startup_provenance(startup, body)

    if all_issues:
        notes = (
            "Flagged unsupported skill/metric token(s) not found in parsed CV: "
            + ", ".join(all_issues)
            + "."
        )
    else:
        notes = (
            "Recognized skill tokens, unit-bound numeric claims, and name/startup mentions matched parsed input."
        )

    return GroundingReport(
        status=status,
        check_label=check_label,
        verified_claims=verified[:10],
        unverified_claims=unverified,
        checked_metrics=checked_metrics,
        unverified_metrics=unverified_metrics,
        facts_used=facts_used,
        citations_used=citations_used,
        claim_provenance=claim_provenance,
        qualitative_caution=qualitative_caution,
        hook_sentence=hook_sentence,
        ollama_attempted=ollama_attempted,
        fallback_reason=fallback_reason,
        notes=notes,
    )


def _compose_grounded_template(
    profile: UserProfile,
    match: MatchedStartup,
    angle: EmailAngle,
) -> tuple[str, str, str]:
    """Deterministic zero-key composer tailored to Mapped-style concise outreach."""
    s = match.startup
    ex = profile.extracted
    founder_first = s.founder.name.split()[0]
    user_name = ex.name or "a builder"
    edu_line = ex.education[0].split(",")[0] if ex.education else "Computer Science engineering"
    loc_city = ex.location.strip()
    loc_phrase = f" in {loc_city}" if loc_city else ""
    hook = _build_hook_sentence(profile, match)
    proof = _pick_relevant_project(profile, s)
    shared_label = match.connection_pills[0] if match.connection_pills else s.sector.split("&")[0].strip()

    if angle == "builder_note":
        subject = f"{shared_label} overlap · {s.company} x {user_name}"
        intro_loc = f"based in {loc_city} " if loc_city else ""
        has_verified_hook = _has_passing_field_check(s, "recent_hook")
        focus_phrase = (
            s.recent_hook.rstrip(".").lower()
            if has_verified_hook
            else f"engineering architecture at {s.company}"
        )
        body = (
            f"Hi {founder_first},\n\n"
            f"I'm {user_name}, a builder {intro_loc}({edu_line}). "
            f"{hook}\n\n"
            f"For context, {_format_proof_clause(proof)}\n\n"
            f"Would love to learn how your engineering team is tackling {focus_phrase}—"
            f"any chance you have 15 minutes for a quick chat next week?\n\n"
            f"Best,\n{user_name}"
        )
    elif angle == "role_pitch":
        subject = f"Builder interested in {s.company} ({shared_label}) · {user_name}"
        edu_loc = f"{edu_line}, {loc_city}" if loc_city else edu_line
        body = (
            f"Hi {founder_first},\n\n"
            f"I'm {user_name} ({edu_loc}). "
            f"{hook}\n\n"
            f"Recently: {proof}\n\n"
            f"I'd love to contribute to {s.company}'s engineering team if you're looking for high-ownership builders. "
            f"Happy to share my resume or jump on a 15-minute intro call whenever convenient.\n\n"
            f"Best,\n{user_name}"
        )
    else:
        # Default: "founder_chat" — concise outreach with zero city assumption or attachment claim
        subj_prefix = f"Quick note from a {loc_city} builder" if loc_city else "Quick note from a CS builder"
        subject = f"{subj_prefix} · {shared_label}"
        body = (
            f"Hi {founder_first},\n\n"
            f"I'm {user_name}, a Computer Science builder from {edu_line}{loc_phrase}. "
            f"{hook}\n\n"
            f"On my end, {_format_proof_clause(proof)}\n\n"
            f"Would you be open to a quick 15-minute chat to learn more about what you're building at {s.company}? "
            f"Happy to share my resume or code links if helpful.\n\n"
            f"Best,\n{user_name}"
        )

    return subject, body, hook


DISALLOWED_OLLAMA_PHRASES = (
    "attached my resume",
    "please find attached",
    "attached cv",
    "i've been following",
    "long-time fan",
    "huge fan",
    "industry-leading",
    "world-class",
    "guaranteed",
    "10x",
)


def _parse_and_validate_ollama_text(
    raw_text: str,
    profile: UserProfile,
    startup: StartupRecord,
    required_hook: str,
) -> tuple[tuple[str, str] | None, str]:
    """Strictly parse anchored 'Subject: ...' output and return (result, sanitized_rejection_reason)."""
    text = raw_text.strip()
    if not text:
        return None, "empty_response"

    # Require anchored 'Subject:' on the first non-empty line (reject conversational preambles)
    lines = text.splitlines()
    first_nonempty_idx = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if first_nonempty_idx is None:
        return None, "empty_response"
    subj_match = re.match(r"^Subject:\s*(.+)$", lines[first_nonempty_idx].strip())
    if not subj_match:
        return None, "missing_subject_prefix"
    subj = subj_match.group(1).strip().strip('"')
    if not (3 <= len(subj) <= 140) or "\n" in subj:
        return None, "invalid_subject_length"

    body = "\n".join(lines[first_nonempty_idx + 1 :]).strip()
    if len(body) < 40:
        return None, "body_too_short"
    if required_hook:
        def _norm_punct(s_in: str) -> str:
            return re.sub(r"\s+", " ", s_in.replace("&", "and").replace("—", "-")).strip()

        if required_hook not in body and _norm_punct(required_hook) not in _norm_punct(body):
            return None, "missing_required_hook"

    low_combined = f"{subj}\n{body}".lower()
    source_low = f"{profile.cv_text}\n{profile.shipped_answer}".lower()
    for phrase in DISALLOWED_OLLAMA_PHRASES:
        if phrase in low_combined and phrase not in source_low:
            return None, "disallowed_phrase"

    # If startup recent_hook check did NOT pass, disallow copying recent_hook prose from hallucinated memory
    if not _has_passing_field_check(startup, "recent_hook"):
        hook_tail = startup.recent_hook.rstrip(".").lower()
        if len(hook_tail) >= 20 and hook_tail in low_combined:
            return None, "uncited_hook_leak"

    cand_grounding = verify_draft_grounding(subj, body, profile, startup, hook_sentence=required_hook)
    if cand_grounding.status != "checks_passed":
        return None, "grounding_rejected"
    return (subj, body), ""


def _try_ollama_generation(
    profile: UserProfile,
    match: MatchedStartup,
    angle: EmailAngle,
    ollama_base_url: str,
    ollama_model: str,
    fallback_hook: str,
    timeout_seconds: float = 45.0,
) -> tuple[tuple[str, str] | None, str]:
    """Attempt local LLM generation via Ollama and return (result, sanitized_fallback_reason)."""
    s = match.startup
    ex = profile.extracted
    founder_first = s.founder.name.split()[0]
    proof = _pick_relevant_project(profile, s)
    angle_desc = {
        "founder_chat": "70-90 words asking for a 15-min chat",
        "builder_note": "80-100 words technical builder note",
        "role_pitch": "85-110 words role outreach",
    }[angle]

    prompt = (
        f"Write a brief plain-spoken cold email ({angle_desc}) from {ex.name or 'a CS builder'} to {founder_first} at {s.company}.\n"
        "Strict rules:\n"
        "1. Line 1 MUST be `Subject: <short subject>`. No greeting before Subject.\n"
        "2. Copy this exact sentence word-for-word in paragraph 1:\n"
        f"{fallback_hook}\n"
        "3. Use ONLY these verified facts (zero invented skills, numbers, attachments, or flattering adjectives):\n"
        f"- Candidate: {ex.name}, {ex.location or 'India'}, {ex.education[0].split(',')[0] if ex.education else 'CS'}\n"
        f"- Skills: {', '.join(ex.skills[:6])}\n"
        f"- Project: {proof}\n"
        f"- Target: {s.founder.name}, {s.founder.role} at {s.company} ({s.one_liner})\n"
        + (f"- Hook context: {s.recent_hook}\n" if _has_passing_field_check(s, "recent_hook") else "")
    )

    try:
        with httpx.Client(timeout=timeout_seconds) as client:
            resp = client.post(
                f"{ollama_base_url}/api/generate",
                json={
                    "model": ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "keep_alive": "5m",
                    "options": {"num_predict": 240, "num_ctx": 1024, "temperature": 0.1},
                },
            )
            if resp.status_code != 200:
                return None, "http_or_connection_error"
            text = (resp.json().get("response") or "").strip()
    except httpx.TimeoutException:
        return None, "timeout_exceeded"
    except Exception:
        return None, "http_or_connection_error"

    return _parse_and_validate_ollama_text(text, profile, s, fallback_hook)


def generate_cold_email(
    profile: UserProfile,
    match: MatchedStartup,
    angle: EmailAngle = "founder_chat",
    use_ollama: bool = True,
    ollama_base_url: str = "http://localhost:11434",
    ollama_model: str = "mistral:latest",
    ollama_timeout_seconds: float = 45.0,
) -> EmailDraft:
    """Generate a personalized, CV-grounded cold email draft using Ollama or zero-key NLG."""
    s = match.startup
    subject, body, hook = _compose_grounded_template(profile, match, angle)
    generator_mode = "grounded-nlg"
    ollama_attempted = bool(use_ollama)
    fallback_reason = ""

    if use_ollama:
        ollama_out, reason = _try_ollama_generation(
            profile=profile,
            match=match,
            angle=angle,
            ollama_base_url=ollama_base_url,
            ollama_model=ollama_model,
            fallback_hook=hook,
            timeout_seconds=ollama_timeout_seconds,
        )
        if ollama_out is not None:
            cand_subject, cand_body = ollama_out
            subject, body = cand_subject, cand_body
            generator_mode = f"ollama ({ollama_model})"
        else:
            fallback_reason = reason

    grounding = verify_draft_grounding(
        subject,
        body,
        profile,
        s,
        hook_sentence=hook,
        ollama_attempted=ollama_attempted,
        fallback_reason=fallback_reason,
    )
    now = utc_now_iso()

    return EmailDraft(
        id=f"drf_{uuid.uuid4().hex[:10]}",
        profile_id=profile.id,
        startup_id=s.id,
        company=s.company,
        founder_name=s.founder.name,
        founder_role=s.founder.role,
        masked_recipient=s.founder.masked_email,
        angle=angle,
        subject=subject,
        body=body,
        generator_mode=generator_mode,
        grounding=grounding,
        status="drafted",
        created_at=now,
        updated_at=now,
    )
