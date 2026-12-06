"""Application configuration with zero hardcoded secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
STARTUPS_PATH = DATA_DIR / "indian_startups.json"
SAMPLE_PROFILES_PATH = DATA_DIR / "sample_profiles.json"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"


@dataclass(frozen=True)
class Settings:
    db_path: Path
    ollama_base_url: str
    ollama_model: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    test_recipient_allowlist: tuple[str, ...]
    public_demo_mode: bool = False
    allow_smtp_self: bool = False
    trust_proxy_headers: bool = False
    auto_download_embeddings: bool = False
    embedding_mode: str = "auto"
    max_pdf_bytes: int = 10 * 1024 * 1024
    profile_ttl_hours: int = 24
    rate_limit_window_sec: int = 60
    rate_limit_max_requests: int = 40

    @classmethod
    def from_env(cls) -> "Settings":
        default_db = Path(os.getenv("REACHMAP_DB_PATH", str(ROOT_DIR / "reachmap.db")))
        allowlist_raw = os.getenv("TEST_RECIPIENT_ALLOWLIST", "")
        allowlist = tuple(
            addr.strip().lower() for addr in allowlist_raw.split(",") if addr.strip()
        )
        demo_flag = os.getenv("REACHMAP_PUBLIC_DEMO_MODE", "").strip().lower() in {"1", "true", "yes"}
        smtp_opt_in = os.getenv("ALLOW_LOCAL_SMTP_SELF", "").strip().lower() in {"1", "true", "yes"}
        trust_proxy = os.getenv("TRUST_PROXY_HEADERS", "").strip().lower() in {"1", "true", "yes"}
        auto_dl = os.getenv("REACHMAP_AUTO_DOWNLOAD_EMBEDDINGS", "").strip().lower() in {"1", "true", "yes"}
        emb_mode = os.getenv("REACHMAP_EMBEDDING_MODE", "auto").strip().lower() or "auto"
        return cls(
            db_path=default_db,
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
            ollama_model=os.getenv("OLLAMA_MODEL", "mistral:latest"),
            smtp_host=os.getenv("SMTP_HOST", "").strip(),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER", "").strip(),
            smtp_password=os.getenv("SMTP_PASSWORD", "").strip(),
            test_recipient_allowlist=allowlist,
            public_demo_mode=demo_flag,
            allow_smtp_self=smtp_opt_in,
            trust_proxy_headers=trust_proxy,
            auto_download_embeddings=auto_dl,
            embedding_mode=emb_mode,
            max_pdf_bytes=int(os.getenv("REACHMAP_MAX_PDF_BYTES", str(10 * 1024 * 1024))),
            profile_ttl_hours=int(os.getenv("REACHMAP_PROFILE_TTL_HOURS", "24")),
            rate_limit_window_sec=int(os.getenv("REACHMAP_RATE_LIMIT_WINDOW_SEC", "60")),
            rate_limit_max_requests=int(os.getenv("REACHMAP_RATE_LIMIT_MAX_REQUESTS", "40")),
        )
