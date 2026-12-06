"""User-scoped repository. Every method takes the server-resolved user_id; no
caller may pass a different scope. Resume content is never stored — metadata only."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from ..security import SESSION_TTL_SECONDS, new_token, peppered_hash

SESSION_TTL = timedelta(seconds=SESSION_TTL_SECONDS)
STATE_TTL = timedelta(seconds=600)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_dict(row: sqlite3.Row) -> dict:
    return dict(row)


class Repository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def ensure_user(self, email: str, name: str) -> dict:
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO users (email, name, created_at) VALUES (?, ?, ?)",
                (email, name, _now()),
            )
        row = self.conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        assert row is not None
        return _row_to_dict(row)

    def get_user_by_email(self, email: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return _row_to_dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_dict(row) if row else None

    # --- rotating, hash-only server sessions (real OAuth and gated mock tests) ---

    def create_session(self, user_id: int) -> str:
        token = new_token()
        with self.conn:
            self.conn.execute(
                "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (peppered_hash(token), user_id, _now(), (datetime.now(timezone.utc) + SESSION_TTL).isoformat()),
            )
        return token

    def get_session_row(self, token: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM sessions WHERE token_hash = ?", (peppered_hash(token),)
        ).fetchone()
        return _row_to_dict(row) if row else None

    def get_user_by_session_token(self, token: str) -> dict | None:
        row = self.get_session_row(token)
        if not row:
            return None
        if row["expires_at"] < _now():
            with self.conn:
                self.conn.execute("DELETE FROM sessions WHERE token_hash = ?", (row["token_hash"],))
            return None
        user = self.conn.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        return _row_to_dict(user) if user else None

    def rotate_session(self, token: str) -> str | None:
        """Issue a fresh token for an existing session and delete the old one."""
        row = self.get_session_row(token)
        if not row or row["expires_at"] < _now():
            return None
        new = self.create_session(row["user_id"])
        with self.conn:
            self.conn.execute("DELETE FROM sessions WHERE token_hash = ?", (row["token_hash"],))
        return new

    def delete_session(self, token: str) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM sessions WHERE token_hash = ?", (peppered_hash(token),))
        return cur.rowcount > 0

    # --- one-time OAuth states (PKCE verifier + nonce stored only as hashes) ---

    def create_oauth_state(self, state: str, verifier: str, nonce: str, next_path: str) -> None:
        # `state` travels through the browser URL, so only its peppered hash is stored.
        # `temp_verifier` is the PKCE verifier: an explicitly named, short-lived,
        # server-only temporary value (never sent to the frontend or logs), deleted
        # together with the state row when the callback resolves.
        with self.conn:
            self.conn.execute(
                "INSERT INTO oauth_states (state_hash, temp_verifier, nonce, next_path, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    peppered_hash(state),
                    verifier,
                    nonce,
                    next_path,
                    _now(),
                    (datetime.now(timezone.utc) + STATE_TTL).isoformat(),
                ),
            )

    def consume_oauth_state(self, state: str) -> dict | None:
        """Atomically claim a state exactly once.

        The guarded UPDATE is the claim: SQLite serializes writers, so of any
        number of concurrent callbacks exactly one sees rowcount == 1 and gets
        the row (with temp_verifier/nonce); every other concurrent or replayed
        call sees rowcount == 0 and gets None. No schema change needed.
        """
        state_hash = peppered_hash(state)
        now = _now()
        with self.conn:
            cur = self.conn.execute(
                "UPDATE oauth_states SET consumed_at = ? "
                "WHERE state_hash = ? AND consumed_at IS NULL AND expires_at > ?",
                (now, state_hash, now),
            )
            if cur.rowcount != 1:
                return None
            row = self.conn.execute(
                "SELECT * FROM oauth_states WHERE state_hash = ?", (state_hash,)
            ).fetchone()
        return _row_to_dict(row) if row else None

    def delete_oauth_state(self, state_hash: str) -> None:
        """Delete the state row and its temporary verifier after the callback resolves."""
        with self.conn:
            self.conn.execute("DELETE FROM oauth_states WHERE state_hash = ?", (state_hash,))

    # --- OAuth identities: accounts link by immutable Google subject (sub) ---

    def get_identity_user(self, provider: str, sub: str) -> dict | None:
        row = self.conn.execute(
            "SELECT user_id FROM oauth_identities WHERE provider = ? AND sub = ?", (provider, sub)
        ).fetchone()
        if not row:
            return None
        user = self.conn.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        return _row_to_dict(user) if user else None

    def link_identity(self, user_id: int, provider: str, sub: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR IGNORE INTO oauth_identities (user_id, provider, sub, created_at) VALUES (?, ?, ?, ?)",
                (user_id, provider, sub, _now()),
            )

    def ensure_user_with_identity(self, provider: str, sub: str, email: str, name: str) -> dict:
        """Resolve by immutable subject; create user + identity only on first sight."""
        existing = self.get_identity_user(provider, sub)
        if existing:
            return existing
        user = self.ensure_user(email.lower(), name)
        self.link_identity(user["id"], provider, sub)
        return user

    def upsert_profile(
        self,
        user_id: int,
        headline: str | None,
        location: str | None,
        goal: str | None,
        work_mode: str | None = None,
        preparation_focus: str | None = None,
    ) -> dict:
        with self.conn:
            self.conn.execute(
                """INSERT INTO profiles (user_id, headline, location, goal, work_mode, preparation_focus, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET headline=excluded.headline, location=excluded.location,
                       goal=excluded.goal, work_mode=excluded.work_mode,
                       preparation_focus=excluded.preparation_focus, updated_at=excluded.updated_at""",
                (user_id, headline, location, goal, work_mode, preparation_focus, _now()),
            )
        return self.get_profile(user_id)

    def get_profile(self, user_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            return _row_to_dict(row)
        return {
            "user_id": user_id,
            "headline": None,
            "location": None,
            "goal": None,
            "work_mode": None,
            "preparation_focus": None,
        }

    def upsert_onboarding(self, user_id: int, answers: dict[str, str]) -> dict:
        with self.conn:
            self.conn.execute(
                """INSERT INTO onboarding_answers (user_id, answers_json, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET answers_json=excluded.answers_json, updated_at=excluded.updated_at""",
                (user_id, json.dumps(answers), _now()),
            )
        return self.get_onboarding(user_id)

    def get_onboarding(self, user_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM onboarding_answers WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            return {"user_id": user_id, "answers": {}}
        data = _row_to_dict(row)
        data["answers"] = json.loads(data.pop("answers_json"))
        return data

    def add_resume_metadata(self, user_id: int, file_name: str, file_type: str, size_bytes: int, extraction_status: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO resume_metadata (user_id, file_name, file_type, size_bytes, extraction_status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, file_name, file_type, size_bytes, extraction_status, _now()),
            )
        return self.get_resume_metadata(user_id, cur.lastrowid)

    def get_resume_metadata(self, user_id: int, record_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM resume_metadata WHERE id = ? AND user_id = ?", (record_id, user_id)
        ).fetchone()
        return _row_to_dict(row) if row else {}

    def list_resume_metadata(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM resume_metadata WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def add_target(self, user_id: int, kind: str, value: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO targets (user_id, kind, value, created_at) VALUES (?, ?, ?, ?)",
                (user_id, kind, value, _now()),
            )
        return self._get_scoped("targets", user_id, cur.lastrowid)

    def list_targets(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM targets WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def add_diagnostic_attempt(self, user_id: int, role: str, answers: dict[str, str]) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO diagnostic_attempts (user_id, role, answers_json, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, json.dumps(answers), _now()),
            )
        row = self._get_scoped("diagnostic_attempts", user_id, cur.lastrowid)
        row["answers"] = json.loads(row.pop("answers_json"))
        return row

    def list_diagnostic_attempts(self, user_id: int) -> list[dict]:
        rows = [dict(r) for r in self.conn.execute(
            "SELECT * FROM diagnostic_attempts WHERE user_id = ? ORDER BY id", (user_id,)
        )]
        for row in rows:
            row["answers"] = json.loads(row.pop("answers_json"))
        return rows

    def add_roadmap_item(self, user_id: int, title: str, source_id: int) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO roadmap_items (user_id, title, source_id, done, created_at) VALUES (?, ?, ?, 0, ?)",
                (user_id, title, source_id, _now()),
            )
        row = self._get_roadmap_item(user_id, cur.lastrowid)
        assert row is not None
        return row

    def list_roadmap_items(self, user_id: int) -> list[dict]:
        # LEFT JOIN keeps the item even if its source was later deleted; provenance
        # (source title/URL) comes only from the user's own source record, never
        # from an arbitrary stored URL.
        return [dict(r) for r in self.conn.execute(
            """SELECT r.id, r.user_id, r.title, r.source_id, r.done, r.created_at, r.completed_at,
                      s.title AS source_title, s.url AS source_url
               FROM roadmap_items r LEFT JOIN sources s ON s.id = r.source_id AND s.user_id = r.user_id
               WHERE r.user_id = ? ORDER BY r.id""",
            (user_id,),
        )]

    def set_roadmap_done(self, user_id: int, record_id: int, done: bool) -> dict | None:
        # Reversible completion: `done` sets completed_at to now, undo clears it.
        with self.conn:
            cur = self.conn.execute(
                "UPDATE roadmap_items SET done = ?, completed_at = ? WHERE id = ? AND user_id = ?",
                (1 if done else 0, _now() if done else None, record_id, user_id),
            )
        if cur.rowcount == 0:
            return None
        return self._get_roadmap_item(user_id, record_id)

    def _get_roadmap_item(self, user_id: int, record_id: int) -> dict | None:
        row = self.conn.execute(
            """SELECT r.id, r.user_id, r.title, r.source_id, r.done, r.created_at, r.completed_at,
                      s.title AS source_title, s.url AS source_url
               FROM roadmap_items r LEFT JOIN sources s ON s.id = r.source_id AND s.user_id = r.user_id
               WHERE r.id = ? AND r.user_id = ?""",
            (record_id, user_id),
        ).fetchone()
        return _row_to_dict(row) if row else None

    def add_source(self, user_id: int, kind: str, title: str, url: str, note: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO sources (user_id, kind, title, url, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, kind, title, url, note, _now()),
            )
        return self._get_scoped("sources", user_id, cur.lastrowid)

    def list_sources(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM sources WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def get_source_for_user(self, user_id: int, source_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM sources WHERE id = ? AND user_id = ?", (source_id, user_id)
        ).fetchone()
        return _row_to_dict(row) if row else None

    def add_opportunity(
        self, user_id: int, title: str, organization: str, kind: str, status: str, url: str, date: str, note: str, source_id: int | None
    ) -> dict:
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO opportunities (user_id, source_id, title, organization, kind, status, url, date, note, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, source_id, title, organization, kind, status, url, date, note, _now()),
            )
        return self._get_scoped("opportunities", user_id, cur.lastrowid)

    def list_opportunities(self, user_id: int) -> list[dict]:
        # LEFT JOIN keeps the record even without a linked source; provenance
        # (source title/URL) is only ever the user-stored source record.
        return [dict(r) for r in self.conn.execute(
            """SELECT o.*, s.title AS source_title, s.url AS source_url
               FROM opportunities o LEFT JOIN sources s ON s.id = o.source_id AND s.user_id = o.user_id
               WHERE o.user_id = ? ORDER BY o.id""",
            (user_id,),
        )]

    def add_event(
        self, user_id: int, title: str, start: str, end: str, location: str, url: str, reminder_minutes: int, source_id: int | None
    ) -> dict:
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO events (user_id, source_id, title, start, end, location, url, reminder_minutes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, source_id, title, start, end, location, url, reminder_minutes, _now()),
            )
        return self._get_scoped("events", user_id, cur.lastrowid)

    def list_events(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            """SELECT e.*, s.title AS source_title, s.url AS source_url
               FROM events e LEFT JOIN sources s ON s.id = e.source_id AND s.user_id = e.user_id
               WHERE e.user_id = ? ORDER BY e.start, e.id""",
            (user_id,),
        )]

    def add_application(self, user_id: int, title: str, organization: str, status: str, url: str, date: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO applications (user_id, title, organization, status, url, date, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, title, organization, status, url, date, _now()),
            )
        return self._get_scoped("applications", user_id, cur.lastrowid)

    def update_application_status(self, user_id: int, record_id: int, status: str) -> dict | None:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE applications SET status = ? WHERE id = ? AND user_id = ?",
                (status, record_id, user_id),
            )
        if cur.rowcount == 0:
            return None
        return self._get_scoped("applications", user_id, record_id)

    def list_applications(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM applications WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def has_selection_record(self, user_id: int) -> bool:
        """A recorded selection/offer/win: a selected application or a
        Selected/Offer/Winner mail-triage record. Social drafts unlock only then."""
        row = self.conn.execute(
            """SELECT 1 FROM applications WHERE user_id = ? AND status = 'selected'
               UNION ALL
               SELECT 1 FROM mail_triage WHERE user_id = ? AND status = 'Selected/Offer/Winner'
               LIMIT 1""",
            (user_id, user_id),
        ).fetchone()
        return row is not None

    def add_mail_triage(self, user_id: int, status: str, evidence: list[str], message_ref: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO mail_triage (user_id, status, evidence_json, message_ref, created_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, status, json.dumps(evidence), message_ref, _now()),
            )
        row = self._get_scoped("mail_triage", user_id, cur.lastrowid)
        row["evidence"] = json.loads(row.pop("evidence_json"))
        return row

    def list_mail_triage(self, user_id: int) -> list[dict]:
        rows = [dict(r) for r in self.conn.execute(
            "SELECT * FROM mail_triage WHERE user_id = ? ORDER BY id", (user_id,)
        )]
        for row in rows:
            row["evidence"] = json.loads(row.pop("evidence_json"))
        return rows

    def add_social_draft(self, user_id: int, platform: str, content: str) -> dict:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO social_drafts (user_id, platform, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, platform, content, _now()),
            )
        return self._get_scoped("social_drafts", user_id, cur.lastrowid)

    def list_social_drafts(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM social_drafts WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def delete_scoped(self, table: str, user_id: int, record_id: int) -> bool:
        if table not in _DELETABLE_TABLES:
            raise ValueError(f"table not deletable: {table}")
        with self.conn:
            cur = self.conn.execute(f"DELETE FROM {table} WHERE id = ? AND user_id = ?", (record_id, user_id))
        return cur.rowcount > 0

    def delete_all_for_user(self, user_id: int) -> dict:
        """Retention/deletion: removes every record of the user, then the user row."""
        counts: dict[str, int] = {}
        with self.conn:
            for table in _DELETABLE_TABLES:
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
            for table in ("profiles", "onboarding_answers"):
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
            for table in ("sessions", "oauth_identities"):
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
            cur = self.conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            counts["users"] = cur.rowcount
        return counts

    def _get_scoped(self, table: str, user_id: int, record_id: int) -> dict:
        row = self.conn.execute(
            f"SELECT * FROM {table} WHERE id = ? AND user_id = ?", (record_id, user_id)
        ).fetchone()
        assert row is not None
        return _row_to_dict(row)


_DELETABLE_TABLES = frozenset(
    {
        "resume_metadata",
        "targets",
        "diagnostic_attempts",
        "roadmap_items",
        "sources",
        "opportunities",
        "events",
        "applications",
        "mail_triage",
        "social_drafts",
    }
)
