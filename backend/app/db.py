"""SQLite persistence layer for ReachMap profiles, drafts, saved flags, and outreach tracker."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator, Optional
import uuid

from .schemas import (
    EmailDraft,
    ExtractedFacts,
    GroundingReport,
    OutreachItem,
    OutreachStatus,
    UserProfile,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_days_since(iso_ts: Optional[str]) -> int:
    if not iso_ts:
        return 0
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        return max(0, delta.days)
    except ValueError:
        return 0


class Database:
    """Thin SQLite repository with session isolation and continuous TTL enforcement."""

    def __init__(self, db_path: Path, profile_ttl_hours: int = 24) -> None:
        self.db_path = Path(db_path)
        self.profile_ttl_hours = profile_ttl_hours
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _purge_expired_in_conn(self, conn: sqlite3.Connection, ttl_hours: int) -> int:
        if ttl_hours <= 0:
            return 0
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=ttl_hours)).isoformat()
        expired = conn.execute(
            "SELECT id FROM profiles WHERE created_at < ?",
            (cutoff,),
        ).fetchall()
        expired_ids = [r["id"] for r in expired]
        if not expired_ids:
            return 0
        placeholders = ",".join("?" for _ in expired_ids)
        conn.execute(f"DELETE FROM saved_startups WHERE profile_id IN ({placeholders})", expired_ids)
        conn.execute(f"DELETE FROM drafts WHERE profile_id IN ({placeholders})", expired_ids)
        conn.execute(f"DELETE FROM outreach WHERE profile_id IN ({placeholders})", expired_ids)
        conn.execute(f"DELETE FROM profiles WHERE id IN ({placeholders})", expired_ids)
        return len(expired_ids)

    @contextmanager
    def _conn(self, *, enforce_ttl: bool = True) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            if enforce_ttl and self.profile_ttl_hours > 0:
                self._purge_expired_in_conn(conn, self.profile_ttl_hours)
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _ensure_column(self, conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

    def _init_schema(self) -> None:
        with self._conn(enforce_ttl=False) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profiles (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL DEFAULT '',
                    cv_text TEXT NOT NULL,
                    shipped_answer TEXT NOT NULL,
                    interests_answer TEXT NOT NULL,
                    extracted_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS saved_startups (
                    profile_id TEXT NOT NULL,
                    session_id TEXT NOT NULL DEFAULT '',
                    startup_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (profile_id, startup_id)
                );

                CREATE TABLE IF NOT EXISTS drafts (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL DEFAULT '',
                    profile_id TEXT NOT NULL,
                    startup_id TEXT NOT NULL,
                    company TEXT NOT NULL,
                    founder_name TEXT NOT NULL,
                    founder_role TEXT NOT NULL,
                    masked_recipient TEXT NOT NULL,
                    angle TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    generator_mode TEXT NOT NULL,
                    grounding_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'drafted',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS outreach (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL DEFAULT '',
                    draft_id TEXT NOT NULL,
                    profile_id TEXT NOT NULL,
                    startup_id TEXT NOT NULL,
                    company TEXT NOT NULL,
                    founder_name TEXT NOT NULL,
                    founder_role TEXT NOT NULL,
                    match_score INTEGER NOT NULL DEFAULT 0,
                    channel TEXT NOT NULL,
                    recipient_display TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    status TEXT NOT NULL,
                    sent_at TEXT,
                    notes TEXT NOT NULL DEFAULT '',
                    eml_preview TEXT NOT NULL DEFAULT ''
                );
                """
            )
            conn.executescript(
                """
                CREATE INDEX IF NOT EXISTS idx_profiles_created_at ON profiles(created_at);
                CREATE INDEX IF NOT EXISTS idx_profiles_session ON profiles(session_id);
                """
            )
            for table in ("profiles", "saved_startups", "drafts", "outreach"):
                self._ensure_column(conn, table, "session_id", "TEXT NOT NULL DEFAULT ''")

    def purge_expired_profiles(self, ttl_hours: int) -> int:
        if ttl_hours <= 0:
            return 0
        with self._conn(enforce_ttl=False) as conn:
            return self._purge_expired_in_conn(conn, ttl_hours)

    def save_profile(
        self,
        cv_text: str,
        shipped_answer: str,
        interests_answer: str,
        extracted: ExtractedFacts,
        session_id: str,
    ) -> UserProfile:
        pid = f"prof_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO profiles (id, session_id, cv_text, shipped_answer, interests_answer, extracted_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, session_id, cv_text, shipped_answer, interests_answer, extracted.model_dump_json(), now),
            )
        return UserProfile(
            id=pid,
            cv_text=cv_text,
            shipped_answer=shipped_answer,
            interests_answer=interests_answer,
            extracted=extracted,
            created_at=now,
        )

    def get_profile(self, profile_id: str, session_id: str) -> Optional[UserProfile]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM profiles WHERE id = ? AND session_id = ?",
                (profile_id, session_id),
            ).fetchone()
        if not row:
            return None
        return UserProfile(
            id=row["id"],
            cv_text=row["cv_text"],
            shipped_answer=row["shipped_answer"],
            interests_answer=row["interests_answer"],
            extracted=ExtractedFacts.model_validate_json(row["extracted_json"]),
            created_at=row["created_at"],
        )

    def get_latest_profile(self, session_id: str) -> Optional[UserProfile]:
        if not session_id:
            return None
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM profiles WHERE session_id = ? ORDER BY created_at DESC LIMIT 1",
                (session_id,),
            ).fetchone()
        if not row:
            return None
        return UserProfile(
            id=row["id"],
            cv_text=row["cv_text"],
            shipped_answer=row["shipped_answer"],
            interests_answer=row["interests_answer"],
            extracted=ExtractedFacts.model_validate_json(row["extracted_json"]),
            created_at=row["created_at"],
        )

    def update_profile_extracted(
        self, profile_id: str, extracted: ExtractedFacts, session_id: str
    ) -> Optional[UserProfile]:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE profiles SET extracted_json = ? WHERE id = ? AND session_id = ?",
                (extracted.model_dump_json(), profile_id, session_id),
            )
            if cur.rowcount == 0:
                return None
        return self.get_profile(profile_id, session_id)

    def delete_profile(self, profile_id: str, session_id: str) -> bool:
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT 1 FROM profiles WHERE id = ? AND session_id = ?",
                (profile_id, session_id),
            ).fetchone()
            if not existing:
                return False
            conn.execute(
                "DELETE FROM saved_startups WHERE profile_id = ? AND session_id = ?",
                (profile_id, session_id),
            )
            conn.execute(
                "DELETE FROM drafts WHERE profile_id = ? AND session_id = ?",
                (profile_id, session_id),
            )
            conn.execute(
                "DELETE FROM outreach WHERE profile_id = ? AND session_id = ?",
                (profile_id, session_id),
            )
            cur = conn.execute(
                "DELETE FROM profiles WHERE id = ? AND session_id = ?",
                (profile_id, session_id),
            )
        return cur.rowcount > 0

    def delete_session_data(self, session_id: str) -> dict[str, int | bool]:
        """Delete ALL profiles, saved flags, drafts, and outreach records belonging to a session."""
        if not session_id:
            return {
                "deleted": False,
                "profiles_deleted": 0,
                "drafts_deleted": 0,
                "outreach_deleted": 0,
                "saved_deleted": 0,
            }
        with self._conn() as conn:
            saved_del = conn.execute(
                "DELETE FROM saved_startups WHERE session_id = ?",
                (session_id,),
            ).rowcount
            drafts_del = conn.execute(
                "DELETE FROM drafts WHERE session_id = ?",
                (session_id,),
            ).rowcount
            outreach_del = conn.execute(
                "DELETE FROM outreach WHERE session_id = ?",
                (session_id,),
            ).rowcount
            profiles_del = conn.execute(
                "DELETE FROM profiles WHERE session_id = ?",
                (session_id,),
            ).rowcount
        return {
            "deleted": True,
            "profiles_deleted": profiles_del,
            "drafts_deleted": drafts_del,
            "outreach_deleted": outreach_del,
            "saved_deleted": saved_del,
        }

    def toggle_saved_startup(self, profile_id: str, startup_id: str, session_id: str) -> Optional[bool]:
        with self._conn() as conn:
            owns = conn.execute(
                "SELECT 1 FROM profiles WHERE id = ? AND session_id = ?",
                (profile_id, session_id),
            ).fetchone()
            if not owns:
                return None
            existing = conn.execute(
                "SELECT 1 FROM saved_startups WHERE profile_id = ? AND startup_id = ? AND session_id = ?",
                (profile_id, startup_id, session_id),
            ).fetchone()
            if existing:
                conn.execute(
                    "DELETE FROM saved_startups WHERE profile_id = ? AND startup_id = ? AND session_id = ?",
                    (profile_id, startup_id, session_id),
                )
                return False
            conn.execute(
                "INSERT INTO saved_startups (profile_id, session_id, startup_id, created_at) VALUES (?, ?, ?, ?)",
                (profile_id, session_id, startup_id, utc_now_iso()),
            )
            return True

    def list_saved_startup_ids(self, profile_id: str, session_id: str) -> set[str]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT startup_id FROM saved_startups WHERE profile_id = ? AND session_id = ?",
                (profile_id, session_id),
            ).fetchall()
        return {r["startup_id"] for r in rows}

    def upsert_draft(self, draft: EmailDraft, session_id: str) -> EmailDraft:
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id FROM drafts WHERE profile_id = ? AND startup_id = ? AND session_id = ? AND status = 'drafted'",
                (draft.profile_id, draft.startup_id, session_id),
            ).fetchone()
            if existing:
                draft.id = existing["id"]
                conn.execute(
                    """
                    UPDATE drafts SET angle = ?, subject = ?, body = ?, generator_mode = ?,
                        grounding_json = ?, updated_at = ?
                    WHERE id = ? AND session_id = ?
                    """,
                    (
                        draft.angle,
                        draft.subject,
                        draft.body,
                        draft.generator_mode,
                        draft.grounding.model_dump_json(),
                        draft.updated_at,
                        draft.id,
                        session_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO drafts (
                        id, session_id, profile_id, startup_id, company, founder_name, founder_role,
                        masked_recipient, angle, subject, body, generator_mode,
                        grounding_json, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        draft.id,
                        session_id,
                        draft.profile_id,
                        draft.startup_id,
                        draft.company,
                        draft.founder_name,
                        draft.founder_role,
                        draft.masked_recipient,
                        draft.angle,
                        draft.subject,
                        draft.body,
                        draft.generator_mode,
                        draft.grounding.model_dump_json(),
                        draft.status,
                        draft.created_at,
                        draft.updated_at,
                    ),
                )
        return draft

    def _row_to_draft(self, row: sqlite3.Row) -> EmailDraft:
        return EmailDraft(
            id=row["id"],
            profile_id=row["profile_id"],
            startup_id=row["startup_id"],
            company=row["company"],
            founder_name=row["founder_name"],
            founder_role=row["founder_role"],
            masked_recipient=row["masked_recipient"],
            angle=row["angle"],
            subject=row["subject"],
            body=row["body"],
            generator_mode=row["generator_mode"],
            grounding=GroundingReport.model_validate_json(row["grounding_json"]),
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_draft(self, draft_id: str, session_id: str) -> Optional[EmailDraft]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM drafts WHERE id = ? AND session_id = ?",
                (draft_id, session_id),
            ).fetchone()
        return self._row_to_draft(row) if row else None

    def list_drafts(self, session_id: str, profile_id: Optional[str] = None) -> list[EmailDraft]:
        if not session_id:
            return []
        with self._conn() as conn:
            if profile_id:
                rows = conn.execute(
                    "SELECT * FROM drafts WHERE session_id = ? AND profile_id = ? ORDER BY updated_at DESC",
                    (session_id, profile_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM drafts WHERE session_id = ? ORDER BY updated_at DESC",
                    (session_id,),
                ).fetchall()
        return [self._row_to_draft(r) for r in rows]

    def update_draft(
        self,
        draft_id: str,
        session_id: str,
        subject: str,
        body: str,
        grounding: GroundingReport,
        angle: Optional[str] = None,
        status: Optional[OutreachStatus] = None,
    ) -> Optional[EmailDraft]:
        now = utc_now_iso()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM drafts WHERE id = ? AND session_id = ?",
                (draft_id, session_id),
            ).fetchone()
            if not row:
                return None
            new_angle = angle or row["angle"]
            new_status = status or row["status"]
            conn.execute(
                """
                UPDATE drafts SET subject = ?, body = ?, angle = ?, grounding_json = ?,
                    status = ?, updated_at = ?
                WHERE id = ? AND session_id = ?
                """,
                (subject, body, new_angle, grounding.model_dump_json(), new_status, now, draft_id, session_id),
            )
        return self.get_draft(draft_id, session_id)

    def delete_draft(self, draft_id: str, session_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM drafts WHERE id = ? AND session_id = ?",
                (draft_id, session_id),
            )
        return cur.rowcount > 0

    def record_outreach(
        self,
        draft: EmailDraft,
        session_id: str,
        match_score: int,
        channel: str,
        recipient_display: str,
        status: OutreachStatus,
        eml_preview: str,
        notes: str = "",
    ) -> OutreachItem:
        oid = f"out_{uuid.uuid4().hex[:10]}"
        sent_at = utc_now_iso()
        with self._conn() as conn:
            conn.execute(
                "UPDATE drafts SET status = ?, updated_at = ? WHERE id = ? AND session_id = ?",
                (status, sent_at, draft.id, session_id),
            )
            conn.execute(
                """
                INSERT INTO outreach (
                    id, session_id, draft_id, profile_id, startup_id, company, founder_name,
                    founder_role, match_score, channel, recipient_display,
                    subject, body, status, sent_at, notes, eml_preview
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    oid,
                    session_id,
                    draft.id,
                    draft.profile_id,
                    draft.startup_id,
                    draft.company,
                    draft.founder_name,
                    draft.founder_role,
                    match_score,
                    channel,
                    recipient_display,
                    draft.subject,
                    draft.body,
                    status,
                    sent_at,
                    notes,
                    eml_preview,
                ),
            )
        return OutreachItem(
            id=oid,
            draft_id=draft.id,
            startup_id=draft.startup_id,
            company=draft.company,
            founder_name=draft.founder_name,
            founder_role=draft.founder_role,
            match_score=match_score,
            channel=channel,
            recipient_display=recipient_display,
            subject=draft.subject,
            body=draft.body,
            status=status,
            sent_at=sent_at,
            days_since_sent=0,
            notes=notes,
            eml_preview=eml_preview,
        )

    def _row_to_outreach(self, row: sqlite3.Row) -> OutreachItem:
        return OutreachItem(
            id=row["id"],
            draft_id=row["draft_id"],
            startup_id=row["startup_id"],
            company=row["company"],
            founder_name=row["founder_name"],
            founder_role=row["founder_role"],
            match_score=row["match_score"],
            channel=row["channel"],
            recipient_display=row["recipient_display"],
            subject=row["subject"],
            body=row["body"],
            status=row["status"],
            sent_at=row["sent_at"],
            days_since_sent=compute_days_since(row["sent_at"]),
            notes=row["notes"],
            eml_preview=row["eml_preview"],
        )

    def get_outreach(self, outreach_id: str, session_id: str) -> Optional[OutreachItem]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM outreach WHERE id = ? AND session_id = ?",
                (outreach_id, session_id),
            ).fetchone()
        return self._row_to_outreach(row) if row else None

    def list_outreach(self, session_id: str, profile_id: Optional[str] = None) -> list[OutreachItem]:
        if not session_id:
            return []
        with self._conn() as conn:
            if profile_id:
                rows = conn.execute(
                    "SELECT * FROM outreach WHERE session_id = ? AND profile_id = ? ORDER BY sent_at DESC",
                    (session_id, profile_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM outreach WHERE session_id = ? ORDER BY sent_at DESC",
                    (session_id,),
                ).fetchall()
        return [self._row_to_outreach(r) for r in rows]

    def update_outreach(
        self,
        outreach_id: str,
        session_id: str,
        status: Optional[OutreachStatus] = None,
        notes: Optional[str] = None,
    ) -> Optional[OutreachItem]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM outreach WHERE id = ? AND session_id = ?",
                (outreach_id, session_id),
            ).fetchone()
            if not row:
                return None
            new_status = status if status is not None else row["status"]
            new_notes = notes if notes is not None else row["notes"]
            conn.execute(
                "UPDATE outreach SET status = ?, notes = ? WHERE id = ? AND session_id = ?",
                (new_status, new_notes, outreach_id, session_id),
            )
            updated = conn.execute(
                "SELECT * FROM outreach WHERE id = ? AND session_id = ?",
                (outreach_id, session_id),
            ).fetchone()
        return self._row_to_outreach(updated)
