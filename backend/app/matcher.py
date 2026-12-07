"""Hybrid startup-founder matching engine (MiniLM semantic + BM25 lexical + structured affinity via RRF)."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
from typing import Optional

# Set single-thread BLAS/OpenMP/tokenizers BEFORE importing torch or sentence_transformers
# to prevent Linux libgomp / worker-thread deadlocks during multi-request ASGI runs or pytest shutdown.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
os.environ.setdefault("KMP_BLOCKTIME", "0")
os.environ.setdefault("RAYON_NUM_THREADS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")

from rank_bm25 import BM25Okapi

from .config import STARTUPS_PATH
from .schemas import MatchedStartup, ScoreBreakdown, StartupRecord, UserProfile

_LOCAL_MODEL_CACHE: dict[str, object] = {}
_STARTUP_EMBED_CACHE: dict[tuple[str, str], object] = {}


def _find_cached_minilm_snapshot(hf_home: str) -> Optional[Path]:
    """Return local cached snapshot directory for all-MiniLM-L6-v2 if present, avoiding HF HTTP probes."""
    roots: list[Path] = []
    if hf_home:
        roots.append(Path(hf_home) / "hub")
        roots.append(Path(hf_home))
    else:
        roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    for root in roots:
        snapshots = root / "models--sentence-transformers--all-MiniLM-L6-v2" / "snapshots"
        if snapshots.exists():
            dirs = sorted([d for d in snapshots.iterdir() if d.is_dir()])
            if dirs:
                return dirs[-1]
    return None


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+#.]+", text.lower())


def _stem_token(tok: str) -> str:
    """Lightweight plural normalization for domain/skill co-occurrence matching."""
    t = tok.lower().strip()
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is", "js", "ts")):
        return t[:-1]
    return t


# Domain-intent equivalence clusters for sector & thematic matching (never hardcoded to company names).
_DOMAIN_CLUSTERS: dict[str, set[str]] = {
    "fintech": {"fintech", "payment", "payments", "upi", "banking", "ledger", "credit", "wealth", "lending", "checkout", "insurtech", "tax", "compliance"},
    "observability": {"observability", "opentelemetry", "telemetry", "monitoring", "apm", "tracing", "clickhouse", "metrics", "logs"},
    "voice_ai": {"voice", "audio", "speech", "asr", "tts", "webrtc", "conversational", "indic", "call"},
    "ai_evals": {"eval", "evals", "evaluation", "guardrail", "guardrails", "agent", "agents", "rag", "llm", "llms", "gateway"},
    "security": {"security", "cybersecurity", "soc2", "iso27001", "backup", "resilience", "compliance", "audit", "iam"},
    "devtools": {"devtools", "testing", "qa", "playwright", "postman", "low-code", "lowcode", "kanban", "graphql", "self-hosted", "open-source"},
    "healthtech": {"healthtech", "healthcare", "clinical", "medical", "radiology", "hospital", "health"},
}


def _extract_domain_clusters(text: str) -> set[str]:
    toks = {_stem_token(t) for t in _tokenize(text)} | set(_tokenize(text))
    found: set[str] = set()
    for cluster, vocab in _DOMAIN_CLUSTERS.items():
        if toks & vocab:
            found.add(cluster)
    return found


def _startup_to_doc(s: StartupRecord) -> str:
    # Unverified founder.education, past_companies, bio, and interests are omitted from ranking vectors until source-audited.
    return " ".join(
        [
            s.company,
            s.sector,
            s.sector,
            s.stage,
            s.hq_city,
            " ".join(s.india_hubs),
            "remote" if s.remote_friendly else "",
            s.one_liner,
            s.why_work_here,
            s.recent_hook,
            " ".join(s.tech_stack),
            " ".join(s.domain_tags),
            " ".join(s.domain_tags),
            s.founder.name,
            s.founder.role,
        ]
    )


def _profile_to_query(profile: UserProfile) -> str:
    ex = profile.extracted
    return " ".join(
        [
            " ".join(ex.interests),
            " ".join(ex.interests),
            profile.interests_answer,
            profile.interests_answer,
            " ".join(ex.target_roles),
            " ".join(ex.skills),
            " ".join(ex.projects),
            " ".join(ex.companies),
            " ".join(ex.education),
            " ".join(ex.preferred_locations),
            profile.shipped_answer,
            profile.cv_text[:1800],
        ]
    ).strip()


class HybridStartupMatcher:
    """Rank Indian startups against a candidate using semantic + BM25 + human/technical affinity fused via RRF."""

    def __init__(
        self,
        startups_path: Path = STARTUPS_PATH,
        *,
        auto_download_embeddings: bool = False,
        embedding_mode: str = "auto",
    ) -> None:
        raw = json.loads(Path(startups_path).read_text(encoding="utf-8"))
        self.startups: list[StartupRecord] = [StartupRecord.model_validate(item) for item in raw]
        self.by_id: dict[str, StartupRecord] = {s.id: s for s in self.startups}

        self._docs: list[str] = [_startup_to_doc(s) for s in self.startups]
        self._doc_tokens: list[list[str]] = [_tokenize(doc) for doc in self._docs]
        self._bm25 = BM25Okapi(self._doc_tokens)

        self._idf: dict[str, float] = {}
        self._tfidf_docs: list[dict[str, float]] = []
        self._init_tfidf()

        n_startups = max(1, len(self.startups))
        tech_df: Counter[str] = Counter()
        for s in self.startups:
            tech_df.update({t.lower() for t in s.tech_stack})
        self._tech_weights: dict[str, float] = {
            t: min(1.35, max(0.50, 0.55 + 0.35 * math.log((1.0 + n_startups) / (1.0 + freq))))
            for t, freq in tech_df.items()
        }

        self._embed_model = None
        self._startup_embeddings = None
        if embedding_mode != "tfidf":
            self._init_embeddings(auto_download=auto_download_embeddings)

    def _init_tfidf(self) -> None:
        """Build IDF weights and L2-normalized TF-IDF document vectors as exact fallback."""
        n_docs = len(self._doc_tokens)
        df: Counter[str] = Counter()
        for toks in self._doc_tokens:
            df.update(set(toks))

        self._idf = {
            tok: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
            for tok, freq in df.items()
        }

        self._tfidf_docs = []
        for toks in self._doc_tokens:
            tf = Counter(toks)
            vec = {tok: (1.0 + math.log(cnt)) * self._idf.get(tok, 1.0) for tok, cnt in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self._tfidf_docs.append({tok: v / norm for tok, v in vec.items()})

    def _init_embeddings(self, *, auto_download: bool = False) -> None:
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        hf_home = os.getenv("HF_HOME", "")
        snap_dir = _find_cached_minilm_snapshot(hf_home)

        if snap_dir is None and not auto_download:
            # Fast offline/empty-cache path: skip importing torch/sentence_transformers & HF HTTP retries
            self._embed_model = None
            self._startup_embeddings = None
            return

        cache_key = str(snap_dir or f"download:{hf_home}")
        docs_hash = hashlib.sha256("\n".join(self._docs).encode("utf-8")).hexdigest()[:16]
        embed_cache_key = (cache_key, docs_hash)
        try:
            model = _LOCAL_MODEL_CACHE.get(cache_key)
            if model is None:
                try:
                    import tqdm

                    tqdm.tqdm.monitor_interval = 0
                except Exception:
                    pass
                try:
                    import torch

                    torch.set_num_threads(1)
                    torch.set_num_interop_threads(1)
                except Exception:
                    pass
                from sentence_transformers import SentenceTransformer

                if snap_dir is not None:
                    model = SentenceTransformer(str(snap_dir), local_files_only=True)
                else:
                    model = SentenceTransformer("all-MiniLM-L6-v2")
                _LOCAL_MODEL_CACHE[cache_key] = model

            cached_vecs = _STARTUP_EMBED_CACHE.get(embed_cache_key)
            if cached_vecs is None:
                cached_vecs = model.encode(
                    self._docs,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                _STARTUP_EMBED_CACHE[embed_cache_key] = cached_vecs
            self._startup_embeddings = cached_vecs
            self._embed_model = model
        except Exception:
            self._embed_model = None
            self._startup_embeddings = None

    def _semantic_scores(self, query_text: str) -> list[float]:
        if self._embed_model is not None and self._startup_embeddings is not None:
            q_vec = self._embed_model.encode(
                [query_text],
                normalize_embeddings=True,
                show_progress_bar=False,
            )[0]
            return [float(sum(a * b for a, b in zip(q_vec, doc_vec))) for doc_vec in self._startup_embeddings]

        # True IDF-weighted TF-IDF cosine similarity
        q_tokens = _tokenize(query_text)
        if not q_tokens:
            return [0.0 for _ in self._docs]
        q_tf = Counter(q_tokens)
        q_vec = {
            tok: (1.0 + math.log(cnt)) * self._idf.get(tok, 1.0)
            for tok, cnt in q_tf.items()
            if tok in self._idf
        }
        q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
        if q_norm == 0.0:
            return [0.0 for _ in self._docs]
        q_unit = {tok: v / q_norm for tok, v in q_vec.items()}
        return [
            sum(q_val * doc_vec.get(tok, 0.0) for tok, q_val in q_unit.items())
            for doc_vec in self._tfidf_docs
        ]

    def _compute_affinity(
        self,
        profile: UserProfile,
        startup: StartupRecord,
    ) -> tuple[float, list[str], list[str], list[str]]:
        ex = profile.extracted
        user_skills_lower = {s.lower(): s for s in ex.skills}
        evidenced_lower = f"{profile.cv_text}\n{profile.shipped_answer}".lower()
        interests_lower = profile.interests_answer.lower()
        cv_and_answers_lower = f"{evidenced_lower}\n{interests_lower}"

        evidenced_stems = {_stem_token(t) for t in _tokenize(evidenced_lower)}
        cand_all_stems = {_stem_token(t) for t in _tokenize(cv_and_answers_lower)}
        cand_interest_clusters = _extract_domain_clusters(
            f"{' '.join(ex.interests)} {interests_lower}"
        )
        cand_evidenced_clusters = _extract_domain_clusters(evidenced_lower)
        cand_all_clusters = cand_evidenced_clusters | cand_interest_clusters
        startup_domain_text = f"{startup.sector} {' '.join(startup.domain_tags)} {startup.one_liner}"
        startup_clusters = _extract_domain_clusters(startup_domain_text)
        sector_overlap_clusters = cand_all_clusters & startup_clusters
        evidenced_sector_clusters = cand_evidenced_clusters & startup_clusters
        interest_sector_clusters = cand_interest_clusters & startup_clusters

        shared_skills: list[str] = []
        shared_themes: list[str] = []
        weighted_skill_sum = 0.0
        for tech in startup.tech_stack:
            t_low = tech.lower()
            in_evidenced = (
                t_low in user_skills_lower
                or re.search(rf"(?<![a-z0-9]){re.escape(t_low)}(?![a-z0-9])", evidenced_lower) is not None
            )
            if in_evidenced:
                if tech not in shared_skills:
                    shared_skills.append(tech)
                    weighted_skill_sum += 0.095 * self._tech_weights.get(t_low, 1.0)
            elif re.search(rf"(?<![a-z0-9]){re.escape(t_low)}(?![a-z0-9])", interests_lower):
                label = f"Interest: {tech}"
                if label not in shared_themes:
                    shared_themes.append(label)

        for tag in startup.domain_tags:
            tag_low = tag.lower()
            tokens = [_stem_token(t) for t in _tokenize(tag_low) if len(t) > 2]
            if tag_low in cv_and_answers_lower or (tokens and all(t in cand_all_stems for t in tokens)):
                if tag not in shared_themes:
                    shared_themes.append(tag)

        # Sector & domain-intent alignment (prevents generic CRUD stack from drowning domain fit)
        sector_tokens = {
            _stem_token(t)
            for t in _tokenize(startup.sector)
            if len(t) > 2 and t not in {"and", "the", "for", "with", "infrastructure", "tools", "platform", "software", "saas"}
        }
        sector_token_hits = sector_tokens & cand_all_stems
        sector_matched = bool(sector_overlap_clusters or sector_token_hits)
        if sector_matched and not shared_themes:
            shared_themes.append(startup.sector)

        # Open-source builder signal (strictly from CV/shipped text, not generic interest text)
        if any("open source" in t.lower() or "open-source" in t.lower() for t in startup.domain_tags + startup.tech_stack):
            if any(k in evidenced_lower for k in ("open source", "open-source", "pr #", "merged", "contributors")):
                if "Open-Source Builder" not in shared_themes:
                    shared_themes.append("Open-Source Builder")

        # Location / remote affinity
        pref_locs_lower = {loc.lower() for loc in ex.preferred_locations}
        city_match = startup.hq_city.lower() in pref_locs_lower or any(
            h.lower() in pref_locs_lower for h in startup.india_hubs
        )
        remote_match = startup.remote_friendly and "remote" in pref_locs_lower

        # Stage affinity
        stage_bonus = 0.08 if startup.stage in {"Seed", "Series A"} and "early" in cv_and_answers_lower else 0.0

        vertical_clusters = {"fintech", "observability", "voice_ai", "ai_evals", "security", "healthtech"}
        sector_bonus = 0.0
        for cl in sector_overlap_clusters:
            if cl in vertical_clusters:
                sector_bonus += 0.14 if cl in interest_sector_clusters else 0.08
                if cl in evidenced_sector_clusters:
                    sector_bonus += 0.10
            else:
                sector_bonus += 0.07
        sector_bonus = min(0.36, sector_bonus)
        if not sector_matched and cand_interest_clusters - {"devtools"} and "open source" not in (cand_all_stems | evidenced_stems):
            sector_bonus -= 0.05

        raw_affinity = max(
            0.0,
            min(0.36, weighted_skill_sum)
            + min(0.20, len(shared_themes) * 0.07)
            + sector_bonus
            + (0.11 if city_match else 0.0)
            + (0.07 if remote_match else 0.0)
            + stage_bonus,
        )

        # Build Mapped-style concise Connection Pills (max 4)
        pills: list[str] = []
        for s in shared_skills[:2]:
            pills.append(s)
        for th in shared_themes:
            if th not in pills and len(pills) < 3:
                pills.append(th)
        if city_match and startup.hq_city not in pills and len(pills) < 4:
            pills.append(startup.hq_city)
        elif remote_match and "Remote-Friendly" not in pills and len(pills) < 4:
            pills.append("Remote-Friendly")
        if not pills:
            pills.append(startup.sector.split("&")[0].strip())

        return (min(1.0, raw_affinity), pills[:4], shared_skills, shared_themes)

    def rank(
        self,
        profile: UserProfile,
        search: str = "",
        city: str = "",
        stage: str = "",
        sector: str = "",
        remote_only: bool = False,
        saved_ids: Optional[set[str]] = None,
    ) -> list[MatchedStartup]:
        """Return ranked Indian startups with RRF fusion and transparent match explanations."""
        saved_set = saved_ids or set()
        query = _profile_to_query(profile)
        sem_raw = self._semantic_scores(query)
        bm25_raw = list(self._bm25.get_scores(_tokenize(query)))
        max_bm25 = max(bm25_raw) if bm25_raw and max(bm25_raw) > 0 else 1.0

        affinities: list[tuple[float, list[str], list[str], list[str]]] = [
            self._compute_affinity(profile, s) for s in self.startups
        ]

        n = len(self.startups)
        sem_order = sorted(range(n), key=lambda i: sem_raw[i], reverse=True)
        bm25_order = sorted(range(n), key=lambda i: bm25_raw[i], reverse=True)
        aff_order = sorted(range(n), key=lambda i: affinities[i][0], reverse=True)

        sem_rank = {idx: r + 1 for r, idx in enumerate(sem_order)}
        bm25_rank = {idx: r + 1 for r, idx in enumerate(bm25_order)}
        aff_rank = {idx: r + 1 for r, idx in enumerate(aff_order)}

        k = 60.0
        scored_indices: list[tuple[int, float, float]] = []
        for i in range(n):
            # Weight semantic (1.0) + BM25 lexical (1.0) + structured affinity (1.25)
            rrf = (
                1.0 / (k + sem_rank[i])
                + 1.0 / (k + bm25_rank[i])
                + 1.25 / (k + aff_rank[i])
            )
            direct_blend = (
                0.35 * max(0.0, sem_raw[i])
                + 0.25 * (bm25_raw[i] / max_bm25)
                + 0.40 * affinities[i][0]
            )
            combined = 0.55 * (rrf * 20.0) + 0.45 * direct_blend
            scored_indices.append((i, combined, rrf))

        scored_indices.sort(key=lambda item: item[1], reverse=True)

        max_comb = scored_indices[0][1] if scored_indices else 1.0
        min_comb = scored_indices[-1][1] if scored_indices else 0.0
        span = max(1e-6, max_comb - min_comb)

        results: list[MatchedStartup] = []
        search_low = search.strip().lower()
        city_low = city.strip().lower()
        stage_low = stage.strip().lower()
        sector_low = sector.strip().lower()

        rank_counter = 0
        for idx, comb, rrf in scored_indices:
            s = self.startups[idx]
            aff_score, pills, shared_skills, shared_themes = affinities[idx]

            if remote_only and not s.remote_friendly:
                continue
            if city_low and city_low != "all":
                hubs = [s.hq_city.lower()] + [h.lower() for h in s.india_hubs]
                if city_low not in hubs:
                    continue
            if stage_low and stage_low != "all" and s.stage.lower() != stage_low:
                continue
            if sector_low and sector_low != "all" and sector_low not in s.sector.lower():
                continue
            if search_low:
                haystack = f"{s.company} {s.founder.name} {s.sector} {s.hq_city} {' '.join(s.tech_stack)} {s.one_liner}".lower()
                if search_low not in haystack:
                    continue

            rank_counter += 1
            normalized_score = int(round(56 + ((comb - min_comb) / span) * 40))
            normalized_score = max(45, min(97, normalized_score))

            reason_parts: list[str] = []
            if shared_skills:
                reason_parts.append(f"CV/project stack: {', '.join(shared_skills[:4])}")
            if shared_themes:
                reason_parts.append(f"Interest/theme overlap: {', '.join(shared_themes[:2])}")
            if s.hq_city.lower() in {loc.lower() for loc in profile.extracted.preferred_locations}:
                reason_parts.append(f"Based in {s.hq_city}")
            elif s.remote_friendly:
                reason_parts.append("Remote-friendly engineering culture")
            if not reason_parts:
                reason_parts.append(f"Aligned with {s.sector.lower()}")

            results.append(
                MatchedStartup(
                    rank=rank_counter,
                    match_score=normalized_score,
                    startup=s,
                    connection_pills=pills,
                    shared_skills=shared_skills,
                    shared_themes=shared_themes,
                    match_reason=" · ".join(reason_parts),
                    score_breakdown=ScoreBreakdown(
                        semantic_score=round(max(0.0, sem_raw[idx]), 3),
                        lexical_bm25_score=round(bm25_raw[idx] / max_bm25, 3),
                        affinity_score=round(aff_score, 3),
                        rrf_combined=round(rrf, 4),
                    ),
                    saved=s.id in saved_set,
                )
            )

        return results
