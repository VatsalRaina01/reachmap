"""Zero-key PDF CV extraction and deterministic structured fact parser."""

from __future__ import annotations

import io
import re
from pypdf import PdfReader
import pdfplumber

from .schemas import ExtractedFacts, HighlightedSpan


SKILL_TAXONOMY: list[str] = [
    "Python",
    "TypeScript",
    "JavaScript",
    "Go",
    "Rust",
    "C++",
    "Java",
    "Kotlin",
    "Haskell",
    "Scala",
    "Ruby",
    "Swift",
    "Terraform",
    "SQL",
    "React.js",
    "React",
    "Next.js",
    "Vue",
    "Flutter",
    "FastAPI",
    "Django",
    "Flask",
    "Node.js",
    "REST APIs",
    "GraphQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "ClickHouse",
    "Redis",
    "ChromaDB",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "HuggingFace",
    "Pandas",
    "LangChain",
    "LangGraph",
    "RAG",
    "BM25",
    "LLMs",
    "LLM Evals",
    "LLM-as-Judge",
    "AI Agents",
    "Tool Calling",
    "Guardrails",
    "MCP",
    "Voice AI",
    "NLP",
    "OpenCV",
    "Computer Vision",
    "CNN",
    "Playwright",
    "Selenium",
    "Docker",
    "Kubernetes",
    "Linux",
    "Git",
    "CI/CD",
    "GitHub Actions",
    "AWS",
    "Firebase",
    "OpenTelemetry",
    "WebRTC",
    "Microservices",
    "Android",
    "Offline-First Mobile",
    "Open Source",
    "Streaming APIs",
    "WebSockets",
    "Kafka",
    "Alembic",
    "pytest",
]

INDIAN_CITIES: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "mumbai": "Mumbai",
    "pune": "Pune",
    "delhi": "Delhi NCR",
    "gurugram": "Delhi NCR",
    "gurgaon": "Delhi NCR",
    "noida": "Delhi NCR",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "thrissur": "Thrissur",
    "kerala": "Kerala",
    "remote": "Remote",
}

THEME_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("AI Agents & Tooling", ("agent", "agentic", "tool calling", "langchain", "langgraph", "mcp", "workflow")),
    ("LLM Evaluation & Reliability", ("eval", "llm-as-judge", "faithfulness", "guardrail", "pii", "regression")),
    ("RAG & Hybrid Search", ("rag", "chromadb", "bm25", "retrieval", "vector", "embedding", "rrf")),
    ("Backend & Distributed Systems", ("fastapi", "django", "flask", "postgresql", "alembic", "outbox", "microservice", "rest api")),
    ("Full-Stack Product", ("react", "typescript", "javascript", "next.js", "flutter", "full-stack", "full stack")),
    ("Open Source", ("open source", "open-source", "pr #", "contributors.md", "github")),
    ("Browser & Testing Automation", ("playwright", "selenium", "pytest", "ci/cd", "testing")),
    ("Mobile & Offline-First", ("kotlin", "android", "flutter", "sqlite", "offline-first")),
    ("ML & Computer Vision", ("pytorch", "tensorflow", "bert", "distilbert", "opencv", "cnn")),
    ("FinTech & Payments", ("fintech", "upi", "razorpay", "payments", "banking")),
    ("Voice & Multilingual AI", ("voice", "speech", "bilingual", "hindi", "indic", "multilingual")),
]


def extract_pdf_text(file_bytes: bytes) -> str:
    """Extract readable text from an uploaded PDF resume with pdfplumber + pypdf fallback."""
    if not file_bytes:
        raise ValueError("Uploaded PDF file is empty.")

    chunks: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                text = page.extract_text(x_tolerance=1.5, y_tolerance=6) or ""
                if text.strip():
                    chunks.append(text.strip())
    except Exception:
        chunks = []

    if not chunks:
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                text = page.extract_text() or ""
                if text.strip():
                    chunks.append(text.strip())
        except Exception as exc:
            raise ValueError(f"Could not parse PDF resume: {exc}") from exc

    joined = "\n".join(chunks).strip()
    if not joined:
        raise ValueError("No selectable text found in PDF. Try pasting your CV text instead.")
    return joined


def _match_skill(skill: str, text_lower: str) -> bool:
    if skill.lower() == "open source":
        return re.search(r"\bopen[\s-]source\b", text_lower) is not None
    escaped = re.escape(skill.lower())
    if skill.lower() in {"c++", "react.js", "node.js", "next.js"}:
        return skill.lower() in text_lower
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return re.search(pattern, text_lower) is not None


def extract_skills(text: str) -> list[str]:
    """Extract normalized canonical skills present in text."""
    text_lower = text.lower()
    found: list[str] = []
    seen_canonical: set[str] = set()
    for skill in SKILL_TAXONOMY:
        if _match_skill(skill, text_lower):
            canonical = "React.js" if skill == "React" else skill
            key = canonical.lower()
            if key not in seen_canonical:
                seen_canonical.add(key)
                found.append(canonical)
    return found


def _extract_name(lines: list[str]) -> str:
    for line in lines[:5]:
        cleaned = line.strip()
        if not cleaned or "@" in cleaned or "http" in cleaned.lower():
            continue
        if any(char.isdigit() for char in cleaned) and len(cleaned) > 25:
            continue
        words = cleaned.split()
        if 1 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.\-']+$", w) for w in words):
            return cleaned.title() if cleaned.isupper() else cleaned
    return ""


def _extract_cities(text: str) -> list[str]:
    lower = text.lower()
    cities: list[str] = []
    for raw, norm in INDIAN_CITIES.items():
        if re.search(rf"\b{re.escape(raw)}\b", lower) and norm not in cities:
            cities.append(norm)
    return cities


def _extract_education(lines: list[str]) -> list[str]:
    edu_pattern = re.compile(
        r"\b(b\.?e\.?|b\.?tech|m\.?tech|b\.?s\.?|m\.?s\.?|m\.?sc|mba|bachelor|master|"
        r"institute of technology|university|college|iit|nit|bits|iiit|vtu|cgpa|gpa)\b",
        re.IGNORECASE,
    )
    items: list[str] = []
    for line in lines:
        if edu_pattern.search(line) and len(line) <= 180:
            cleaned = re.sub(r"^[\-\*\u2022\s]+", "", line).strip()
            cleaned = re.sub(r"^education\s*:\s*", "", cleaned, flags=re.IGNORECASE).strip()
            if cleaned and cleaned not in items:
                items.append(cleaned)
        if len(items) >= 3:
            break
    return items


def _is_section_header(low: str, stripped: str) -> bool:
    if "|" in stripped or len(stripped) > 50:
        return False
    body_after_colon = stripped.split(":", 1)[1].strip() if ":" in stripped else ""
    if body_after_colon:
        return False
    header_key = low.rstrip(":").strip()
    return header_key in {
        "education",
        "experience",
        "work experience",
        "internships",
        "employment",
        "projects",
        "key engineering projects",
        "open source",
        "open-source contributions",
        "skills",
        "technical skills",
        "achievements",
        "academic milestones & accomplishments",
    }


def _extract_companies(lines: list[str]) -> list[str]:
    exp_markers = (
        "intern", "software engineer", "developer", "founder", "co-founder",
        "researcher", "analyst", "tech lead", "product manager",
    )
    items: list[str] = []
    in_exp = False
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        stripped = re.sub(r"^[\-\*\u2022\u2013\s]+", "", raw_line).strip()
        low = stripped.lower()
        if low.rstrip(":") in {"experience", "work experience", "internships", "employment"} and (
            ":" not in low or not low.split(":", 1)[1].strip()
        ):
            in_exp = True
            i += 1
            continue
        if _is_section_header(low, stripped):
            in_exp = False
            i += 1
            continue
        if in_exp:
            head = stripped.split(":", 1)[0].strip() if ":" in stripped else stripped
            head = head.split("|", 1)[0].strip()
            head_low = head.lower()
            if any(marker in head_low for marker in exp_markers) and len(head) <= 110:
                org_suffix = ""
                if i + 1 < len(lines) and not raw_line.lstrip().startswith(("-", "*", "•", "–")):
                    nxt = lines[i + 1].strip()
                    if (
                        nxt
                        and not nxt.startswith(("–", "-", "*", "•"))
                        and not _is_section_header(nxt.lower(), nxt)
                        and len(nxt) <= 55
                    ):
                        org_suffix = f" · {nxt}"
                        i += 1
                entry = f"{head}{org_suffix}"
                if entry not in items:
                    items.append(entry)
        elif any(marker in stripped.lower() for marker in exp_markers) and len(stripped) <= 110:
            head = stripped.split(":", 1)[0].strip()
            if head not in items:
                items.append(head)
        if len(items) >= 5:
            break
        i += 1
    return items


def _extract_projects(lines: list[str]) -> list[str]:
    items: list[str] = []
    in_projects = False
    for line in lines:
        stripped = re.sub(r"^[\-\*\u2022\u2013\s]+", "", line).strip()
        low = stripped.lower()
        if low.rstrip(":") in {"projects", "key engineering projects"} and (
            ":" not in low or not low.split(":", 1)[1].strip()
        ):
            in_projects = True
            continue
        if _is_section_header(low, stripped) or low.startswith((
            "skills:", "technical skills:", "programming languages:",
            "education:", "experience:", "achievements:",
        )):
            in_projects = False
            continue
        if in_projects and "|" in stripped:
            title = stripped.split("|", 1)[0].strip()
            if 3 <= len(title) <= 85 and title not in items:
                items.append(title)
        elif in_projects and ":" in stripped:
            title, after = stripped.split(":", 1)
            title = title.strip()
            if after.strip() and 3 <= len(title) <= 75 and len(title.split()) <= 7 and title not in items:
                items.append(title)
        if len(items) >= 5:
            break
    return items


def _extract_achievements(lines: list[str]) -> list[str]:
    ach_kw = ("gate ", "air ", "rank", "pr #", "merged", "published", "ijsrem", "ieee", "winner", "hackathon", "isi limit")
    items: list[str] = []
    for line in lines:
        stripped = re.sub(r"^[\-\*\u2022\s]+", "", line).strip()
        low = stripped.lower()
        if any(kw in low for kw in ach_kw) and len(stripped) <= 160:
            if stripped not in items:
                items.append(stripped)
        if len(items) >= 4:
            break
    return items


def _extract_themes(combined_text: str) -> list[str]:
    low = combined_text.lower()
    themes: list[str] = []
    for theme, keywords in THEME_RULES:
        if any(kw in low for kw in keywords):
            themes.append(theme)
    return themes[:6]


def _extract_target_roles(interests_answer: str, cv_text: str) -> list[str]:
    combined = f"{interests_answer}\n{cv_text}".lower()
    roles: list[str] = []
    role_map = [
        ("AI / LLM Engineer", ("ai", "llm", "agent", "rag", "ml")),
        ("Full-Stack Engineer", ("full-stack", "full stack", "react", "frontend")),
        ("Backend Engineer", ("backend", "fastapi", "django", "api", "postgresql", "go")),
        ("Founding / Product Engineer", ("early-stage", "early stage", "startup", "product", "founding")),
    ]
    for label, kws in role_map:
        if any(k in combined for k in kws):
            roles.append(label)
    return roles or ["Full-Stack / AI Engineer"]


def _build_highlighted_spans(
    shipped_answer: str,
    interests_answer: str,
    skills: list[str],
    cities: list[str],
) -> list[HighlightedSpan]:
    """Identify exact phrases inside user's qualitative answers for blue-underline UI highlights."""
    spans: list[HighlightedSpan] = []
    seen: set[str] = set()
    answer_text = f"{shipped_answer}\n{interests_answer}"

    for skill in skills:
        match = re.search(rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])", answer_text, flags=re.IGNORECASE)
        if match:
            exact = match.group(0)
            if exact.lower() not in seen:
                seen.add(exact.lower())
                spans.append(HighlightedSpan(text=exact, category="skill"))

    for city in cities:
        match = re.search(rf"\b{re.escape(city)}\b", answer_text, flags=re.IGNORECASE)
        if match:
            exact = match.group(0)
            if exact.lower() not in seen:
                seen.add(exact.lower())
                spans.append(HighlightedSpan(text=exact, category="location"))

    phrase_patterns = [
        (r"PromptGate|TaskMesh|ReviewPulse|PayTrace|ClinicFlow", "project"),
        (r"LLM-as-judge|hybrid search|Reciprocal Rank Fusion|AI agents?|eval(?:uation)?s?|guardrails?|developer tools?|observability|fintech", "theme"),
    ]
    for pat, cat in phrase_patterns:
        for m in re.finditer(pat, answer_text, flags=re.IGNORECASE):
            exact = m.group(0)
            if exact.lower() not in seen:
                seen.add(exact.lower())
                spans.append(HighlightedSpan(text=exact, category=cat))

    return spans[:18]


def parse_profile_facts(
    cv_text: str,
    shipped_answer: str = "",
    interests_answer: str = "",
    target_locations: list[str] | None = None,
) -> ExtractedFacts:
    """Parse CV + qualitative answers into suggested 'What ReachMap Read' facts for user review."""
    combined = "\n".join(p for p in (cv_text, shipped_answer, interests_answer) if p).strip()
    evidenced = "\n".join(p for p in (cv_text, shipped_answer) if p).strip()
    lines = [ln.strip() for ln in cv_text.splitlines() if ln.strip()]

    name = _extract_name(lines)
    cv_cities = _extract_cities(cv_text)
    answer_cities = _extract_cities(f"{shipped_answer}\n{interests_answer}")
    preferred_locs = list(dict.fromkeys((target_locations or []) + answer_cities + cv_cities))
    # Do NOT invent or assume a default city like Bengaluru when no city appears in input
    location = cv_cities[0] if cv_cities else (preferred_locs[0] if preferred_locs else "")

    # Separate skills evidenced in CV/shipped work from topics merely named in future interests
    skills = extract_skills(evidenced)
    all_detected_skills = extract_skills(combined)
    education = _extract_education(lines)
    companies = _extract_companies(lines)
    projects = _extract_projects(lines)
    achievements = _extract_achievements(lines)
    interests = _extract_themes(combined)
    target_roles = _extract_target_roles(interests_answer, cv_text)
    highlighted = _build_highlighted_spans(shipped_answer, interests_answer, all_detected_skills, preferred_locs)

    return ExtractedFacts(
        name=name,
        location=location,
        education=education,
        companies=companies,
        skills=skills,
        projects=projects,
        achievements=achievements,
        interests=interests,
        target_roles=target_roles,
        preferred_locations=preferred_locs,
        highlighted_spans=highlighted,
    )
