"""User-scoped repository. Every method takes the server-resolved user_id; no
caller may pass a different scope. Resume content is never stored — metadata only."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from ..security import SESSION_TTL_SECONDS, new_token, peppered_hash
from ..services.onboarding import initial_fields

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
        # Legacy records endpoint: never touches the Task 15 columns
        # (full_name / experience_level), so an old client cannot wipe them.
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
            "full_name": None,
            "experience_level": None,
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

    # --- versioned server-owned onboarding state (Task 14) ---

    def get_onboarding_state(self, user_id: int) -> dict | None:
        """Raw persisted state row, or None when the user has none yet."""
        row = self.conn.execute("SELECT * FROM onboarding_state WHERE user_id = ?", (user_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def put_onboarding_state(self, user_id: int, version: int, step: str, status: str, completed_at: str | None) -> dict:
        with self.conn:
            self.conn.execute(
                """INSERT INTO onboarding_state (user_id, version, step, status, completed_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET version=excluded.version, step=excluded.step,
                       status=excluded.status, completed_at=excluded.completed_at, updated_at=excluded.updated_at""",
                (user_id, version, step, status, completed_at, _now(), _now()),
            )
        row = self.get_onboarding_state(user_id)
        assert row is not None
        return row

    # --- Task 15: profile draft autosave + atomic reviewed-profile submit ---

    def get_profile_draft(self, user_id: int) -> dict:
        row = self.conn.execute("SELECT * FROM profile_drafts WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            return {"draft": None, "updated_at": None}
        data = _row_to_dict(row)
        return {"draft": json.loads(data["draft_json"]), "updated_at": data["updated_at"]}

    def put_profile_draft(self, user_id: int, draft: dict) -> dict:
        with self.conn:
            self.conn.execute(
                """INSERT INTO profile_drafts (user_id, draft_json, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET draft_json=excluded.draft_json, updated_at=excluded.updated_at""",
                (user_id, json.dumps(draft), _now()),
            )
        return self.get_profile_draft(user_id)

    def get_reviewed_profile(self, user_id: int) -> dict:
        """Assemble the reviewed profile. Provenance is server-stamped: every
        persisted value is 'manual' in Task 15 — no parser has run."""
        profile = self.get_profile(user_id)
        targets = self.list_targets(user_id)
        review = self.conn.execute("SELECT * FROM reviewed_profile WHERE user_id = ?", (user_id,)).fetchone()
        resumes = self.list_resume_metadata(user_id)
        return {
            "full_name": profile["full_name"],
            "headline": profile["headline"],
            "location": profile["location"],
            "goal": profile["goal"],
            "work_mode": profile["work_mode"],
            "experience_level": profile["experience_level"],
            "preparation_focus": profile["preparation_focus"],
            "target_roles": [t["value"] for t in targets if t["kind"] == "role"],
            "target_companies": [t["value"] for t in targets if t["kind"] == "company"],
            "preferred_locations": [self._provenance(r, "value") for r in self._list(user_id, "preferred_locations")],
            "education": [self._provenance(r) for r in self._list(user_id, "education_entries")],
            "experience": [self._provenance(r) for r in self._list(user_id, "experience_entries")],
            "skills": [self._provenance(r, "value") for r in self._list(user_id, "skills")],
            "projects": [self._provenance(r) for r in self._list(user_id, "projects")],
            "certifications": [self._provenance(r) for r in self._list(user_id, "certifications")],
            "achievements": [self._provenance(r) for r in self._list(user_id, "achievements")],
            "links": [self._provenance(r) for r in self._list(user_id, "profile_links")],
            "reviewed_at": review["reviewed_at"] if review else None,
            "resume": resumes[-1] if resumes else None,
        }

    def submit_profile(self, user_id: int, draft: dict, onboarding_fields: dict) -> dict:
        """Atomically replace the user's reviewed profile: every section table
        is rewritten in one transaction, targets are replaced (no duplicated
        nested entries), identity/session rows are untouched, and the onboarding
        state machine's completion is written in the same transaction."""
        now = _now()
        with self.conn:
            for table in _PROFILE_SECTION_TABLES:
                self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
            for entry in draft["education"]:
                self.conn.execute(
                    """INSERT INTO education_entries (user_id, institution, degree, branch, start_year, end_year, grade, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, entry["institution"], entry.get("degree"), entry.get("branch"), entry.get("start_year"), entry.get("end_year"), entry.get("grade"), now),
                )
            for entry in draft["experience"]:
                self.conn.execute(
                    """INSERT INTO experience_entries (user_id, kind, organization, role, location, start_date, end_date, is_current, description, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, entry["kind"], entry["organization"], entry["role"], entry.get("location"), entry.get("start_date"), entry.get("end_date"), 1 if entry.get("is_current") else 0, entry.get("description"), now),
                )
            for value in draft["skills"]:
                self.conn.execute("INSERT INTO skills (user_id, value, created_at) VALUES (?, ?, ?)", (user_id, value, now))
            for entry in draft["projects"]:
                self.conn.execute(
                    "INSERT INTO projects (user_id, title, description, technologies, url, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, entry["title"], entry.get("description"), entry.get("technologies"), entry.get("url"), now),
                )
            for entry in draft["certifications"]:
                self.conn.execute(
                    "INSERT INTO certifications (user_id, title, issuer, issue_date, url, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, entry["title"], entry.get("issuer"), entry.get("issue_date"), entry.get("url"), now),
                )
            for entry in draft["achievements"]:
                self.conn.execute(
                    "INSERT INTO achievements (user_id, title, description, date, url, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (user_id, entry["title"], entry.get("description"), entry.get("date"), entry.get("url"), now),
                )
            for value in draft["preferred_locations"]:
                self.conn.execute("INSERT INTO preferred_locations (user_id, value, created_at) VALUES (?, ?, ?)", (user_id, value, now))
            for link in draft.get("links", []):
                self.conn.execute(
                    "INSERT INTO profile_links (user_id, label, url, created_at) VALUES (?, ?, ?, ?)",
                    (user_id, link["label"], link["url"], now),
                )
            # Preserve legacy headline/preparation_focus and identity rows.
            existing = self.conn.execute("SELECT headline, preparation_focus FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
            headline = existing["headline"] if existing else None
            preparation_focus = existing["preparation_focus"] if existing else None
            self.conn.execute(
                """INSERT INTO profiles (user_id, headline, location, goal, work_mode, preparation_focus, full_name, experience_level, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET location=excluded.location, goal=excluded.goal,
                       work_mode=excluded.work_mode, full_name=excluded.full_name,
                       experience_level=excluded.experience_level, updated_at=excluded.updated_at""",
                (user_id, headline, draft.get("location"), draft.get("goal"), draft.get("work_mode"), preparation_focus, draft.get("full_name"), draft.get("experience_level"), now),
            )
            self.conn.execute("DELETE FROM targets WHERE user_id = ?", (user_id,))
            for role in draft["target_roles"]:
                self.conn.execute("INSERT INTO targets (user_id, kind, value, created_at) VALUES (?, 'role', ?, ?)", (user_id, role, now))
            for company in draft["target_companies"]:
                self.conn.execute("INSERT INTO targets (user_id, kind, value, created_at) VALUES (?, 'company', ?, ?)", (user_id, company, now))
            self.conn.execute(
                """INSERT INTO reviewed_profile (user_id, reviewed_at, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET reviewed_at=excluded.reviewed_at, updated_at=excluded.updated_at""",
                (user_id, now, now),
            )
            self.conn.execute(
                """INSERT INTO onboarding_state (user_id, version, step, status, completed_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET version=excluded.version, step=excluded.step,
                       status=excluded.status, completed_at=excluded.completed_at, updated_at=excluded.updated_at""",
                (user_id, onboarding_fields["version"], onboarding_fields["step"], onboarding_fields["status"], onboarding_fields["completed_at"], now, now),
            )
        return self.get_reviewed_profile(user_id)

    def _list(self, user_id: int, table: str) -> list[dict]:
        # Stable ordering: insertion order by primary key.
        return [dict(r) for r in self.conn.execute(f"SELECT * FROM {table} WHERE user_id = ? ORDER BY id", (user_id,))]

    @staticmethod
    def _provenance(row: dict, value_key: str | None = None) -> dict:
        data = _row_to_dict(row)
        if value_key is not None:
            data = {"value": data[value_key], "id": data["id"], "created_at": data["created_at"]}
        data["provenance"] = "manual"  # server-stamped; no parser has run in Task 15
        return data

    # --- Task 16: server-owned extraction drafts (never raw bytes/text) ---

    def replace_extraction_draft(
        self,
        user_id: int,
        *,
        run_id: str,
        file_name: str,
        file_type: str,
        size_bytes: int,
        parser_version: str,
        draft: dict,
        mock: bool,
        ttl_seconds: int,
    ) -> dict:
        """One transaction: a newer successful extraction supersedes the earlier
        unreviewed draft, and replacing the resume drops its metadata rows."""
        now = datetime.now(timezone.utc)
        expires = now + timedelta(seconds=ttl_seconds)
        with self.conn:
            self.conn.execute("DELETE FROM extraction_drafts WHERE user_id = ?", (user_id,))
            self.conn.execute("DELETE FROM resume_metadata WHERE user_id = ?", (user_id,))
            self.conn.execute(
                "INSERT INTO resume_metadata (user_id, file_name, file_type, size_bytes, extraction_status, created_at) VALUES (?, ?, ?, ?, 'extracted', ?)",
                (user_id, file_name, file_type, size_bytes, now.isoformat()),
            )
            self.conn.execute(
                """INSERT INTO extraction_drafts (user_id, run_id, resume_file_name, resume_file_type, resume_size_bytes,
                                                  status, parser_version, schema_version, mock, draft_json, created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?, 'ready', ?, ?, ?, ?, ?, ?)""",
                (
                    user_id,
                    run_id,
                    file_name,
                    file_type,
                    size_bytes,
                    parser_version,
                    draft["schema_version"],
                    1 if mock else 0,
                    json.dumps(draft),
                    now.isoformat(),
                    expires.isoformat(),
                ),
            )
        row = self.get_extraction_draft_record(user_id)
        assert row is not None
        return row

    def get_extraction_draft_record(self, user_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM extraction_drafts WHERE user_id = ?", (user_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def get_usable_extraction_draft(self, user_id: int) -> dict | None:
        """The current draft, or None when absent or expired. Expired drafts are
        unusable and removed on read."""
        row = self.get_extraction_draft_record(user_id)
        if row is None:
            return None
        if row["expires_at"] < _now():
            with self.conn:
                self.conn.execute("DELETE FROM extraction_drafts WHERE user_id = ?", (user_id,))
            return None
        return row

    def delete_resume_extraction(self, user_id: int) -> dict:
        """Removing the resume removes its unreviewed extraction draft and the
        safe resume metadata rows."""
        counts: dict[str, int] = {}
        with self.conn:
            for table in ("extraction_drafts", "resume_metadata"):
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
        return counts

    # --- Task 16: Delete career profile (one transaction; account/session preserved) ---

    def delete_career_profile(self, user_id: int) -> dict:
        """Delete every user-scoped career record in one transaction and reset the
        onboarding state to the first step of the current version. The user row,
        sessions, and OAuth identities are preserved. On any failure the whole
        transaction rolls back — partial deletion is not allowed."""
        counts: dict[str, int] = {}
        with self.conn:
            # diagnostic_answers has no user_id column; remove it with its sessions first.
            cur = self.conn.execute(
                "DELETE FROM diagnostic_answers WHERE session_id IN (SELECT id FROM diagnostic_sessions WHERE user_id = ?)",
                (user_id,),
            )
            counts["diagnostic_answers"] = cur.rowcount
            for table in _CAREER_PROFILE_TABLES:
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
            fields = initial_fields()
            self.conn.execute(
                """INSERT INTO onboarding_state (user_id, version, step, status, completed_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, NULL, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET version=excluded.version, step=excluded.step,
                       status=excluded.status, completed_at=NULL, updated_at=excluded.updated_at""",
                (user_id, fields["version"], fields["step"], fields["status"], _now(), _now()),
            )
        return counts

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

    # --- Task 17: adaptive diagnostic sessions (versioned bank/rubric, answers) ---

    def create_diagnostic_session(
        self,
        user_id: int,
        *,
        mode: str,
        target_role: str | None,
        question_set_version: int,
        rubric_version: int,
        market_context: dict | None,
        questions: list[dict] | None = None,
    ) -> dict:
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO diagnostic_sessions (user_id, mode, target_role, question_set_version, rubric_version,
                                                   status, market_context_json, questions_json, started_at)
                   VALUES (?, ?, ?, ?, ?, 'in_progress', ?, ?, ?)""",
                (
                    user_id,
                    mode,
                    target_role,
                    question_set_version,
                    rubric_version,
                    json.dumps(market_context) if market_context else None,
                    json.dumps(questions) if questions else None,
                    _now(),
                ),
            )
        return self._get_scoped("diagnostic_sessions", user_id, cur.lastrowid)

    def get_diagnostic_session(self, user_id: int, session_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM diagnostic_sessions WHERE id = ? AND user_id = ?", (session_id, user_id)
        ).fetchone()
        return _row_to_dict(row) if row else None

    def list_diagnostic_sessions(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM diagnostic_sessions WHERE user_id = ? ORDER BY id", (user_id,)
        )]

    def get_diagnostic_answers(self, session_id: int) -> dict[str, dict]:
        rows = self.conn.execute(
            "SELECT question_id, answer, answer_mode, answered_at FROM diagnostic_answers WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
        return {row["question_id"]: dict(row) for row in rows}

    def upsert_diagnostic_answer(self, session_id: int, question_id: str, answer: str, answer_mode: str) -> dict:
        """One answer per question per session; re-answering revises it in place."""
        with self.conn:
            self.conn.execute(
                """INSERT INTO diagnostic_answers (session_id, question_id, answer, answer_mode, answered_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(session_id, question_id) DO UPDATE SET answer=excluded.answer,
                       answer_mode=excluded.answer_mode, answered_at=excluded.answered_at""",
                (session_id, question_id, answer, answer_mode, _now()),
            )
        row = self.conn.execute(
            "SELECT question_id, answer, answer_mode, answered_at FROM diagnostic_answers WHERE session_id = ? AND question_id = ?",
            (session_id, question_id),
        ).fetchone()
        assert row is not None
        return dict(row)

    def complete_diagnostic_session(
        self,
        user_id: int,
        session_id: int,
        *,
        result: dict,
        integrity_affirmed_at: str,
    ) -> dict | None:
        """One transaction: mark the session completed with its computed result
        and integrity affirmation, and — for a goal diagnostic — also record a
        legacy diagnostic attempt so existing attempt-based flows keep working."""
        session = self.get_diagnostic_session(user_id, session_id)
        if session is None or session["status"] != "in_progress":
            return None
        with self.conn:
            self.conn.execute(
                """UPDATE diagnostic_sessions SET status = 'completed', result_json = ?, integrity_affirmed = 1,
                       integrity_affirmed_at = ?, completed_at = ? WHERE id = ? AND user_id = ?""",
                (json.dumps(result), integrity_affirmed_at, _now(), session_id, user_id),
            )
            if session["mode"] == "goal_diagnostic" and session["target_role"]:
                answers = self.get_diagnostic_answers(session_id)
                self.conn.execute(
                    "INSERT INTO diagnostic_attempts (user_id, role, answers_json, created_at) VALUES (?, ?, ?, ?)",
                    (user_id, session["target_role"], json.dumps({qid: a["answer"] for qid, a in answers.items()}), _now()),
                )
        row = self.get_diagnostic_session(user_id, session_id)
        assert row is not None
        return row

    def confirm_diagnostic_goal(self, user_id: int, session_id: int, path: str) -> dict | None:
        """Explicit confirmation turns a suggested career path into the active
        goal: one transaction records it on the session and adds the role target
        if the user does not have it yet."""
        session = self.get_diagnostic_session(user_id, session_id)
        if session is None or session["status"] != "completed" or session["mode"] != "career_discovery":
            return None
        with self.conn:
            self.conn.execute(
                "UPDATE diagnostic_sessions SET confirmed_goal = ? WHERE id = ? AND user_id = ? AND confirmed_goal IS NULL",
                (path, session_id, user_id),
            )
            exists = self.conn.execute(
                "SELECT 1 FROM targets WHERE user_id = ? AND kind = 'role' AND value = ?", (user_id, path)
            ).fetchone()
            if not exists:
                self.conn.execute(
                    "INSERT INTO targets (user_id, kind, value, created_at) VALUES (?, 'role', ?, ?)",
                    (user_id, path, _now()),
                )
        row = self.get_diagnostic_session(user_id, session_id)
        assert row is not None
        return row

    def upsert_action_engagement(self, user_id: int, action_id: str, action_type: str, state: str, note: str) -> dict:
        """One engagement row per (user, action): saving again moves the state."""
        now = _now()
        with self.conn:
            self.conn.execute(
                """INSERT INTO development_action_engagements
                       (user_id, action_id, action_type, state, note, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (user_id, action_id) DO UPDATE SET
                       action_type = excluded.action_type,
                       state = excluded.state,
                       note = excluded.note,
                       updated_at = excluded.updated_at""",
                (user_id, action_id, action_type, state, note, now, now),
            )
        row = self.conn.execute(
            "SELECT * FROM development_action_engagements WHERE user_id = ? AND action_id = ?",
            (user_id, action_id),
        ).fetchone()
        assert row is not None
        return _row_to_dict(row)

    def get_action_engagement(self, user_id: int, action_id: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM development_action_engagements WHERE user_id = ? AND action_id = ?",
            (user_id, action_id),
        ).fetchone()
        return _row_to_dict(row) if row else None

    def list_action_engagements(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM development_action_engagements WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user_id,),
        )]

    def delete_action_engagement(self, user_id: int, action_id: str) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "DELETE FROM development_action_engagements WHERE user_id = ? AND action_id = ?",
                (user_id, action_id),
            )
        return cur.rowcount > 0

    def dismiss_profile_suggestion(self, user_id: int, suggestion_id: str) -> dict:
        """Record the user's explicit dismissal of one derived suggestion."""
        with self.conn:
            self.conn.execute(
                """INSERT INTO profile_suggestion_dismissals (user_id, suggestion_id, created_at)
                   VALUES (?, ?, ?)
                   ON CONFLICT (user_id, suggestion_id) DO NOTHING""",
                (user_id, suggestion_id, _now()),
            )
        row = self.conn.execute(
            "SELECT * FROM profile_suggestion_dismissals WHERE user_id = ? AND suggestion_id = ?",
            (user_id, suggestion_id),
        ).fetchone()
        assert row is not None
        return _row_to_dict(row)

    def list_profile_suggestion_dismissals(self, user_id: int) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM profile_suggestion_dismissals WHERE user_id = ? ORDER BY id",
            (user_id,),
        )]

    def restore_profile_suggestion(self, user_id: int, suggestion_id: str) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "DELETE FROM profile_suggestion_dismissals WHERE user_id = ? AND suggestion_id = ?",
                (user_id, suggestion_id),
            )
        return cur.rowcount > 0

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
            # diagnostic_answers has no user_id column; remove it with its sessions first.
            cur = self.conn.execute(
                "DELETE FROM diagnostic_answers WHERE session_id IN (SELECT id FROM diagnostic_sessions WHERE user_id = ?)",
                (user_id,),
            )
            counts["diagnostic_answers"] = cur.rowcount
            for table in _DELETABLE_TABLES:
                cur = self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
                counts[table] = cur.rowcount
            for table in ("profiles", "onboarding_answers", "onboarding_state", "profile_drafts", "reviewed_profile", "extraction_drafts"):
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
        "education_entries",
        "experience_entries",
        "skills",
        "projects",
        "certifications",
        "achievements",
        "preferred_locations",
        "profile_links",
        "extraction_drafts",
        "diagnostic_sessions",
        "development_action_engagements",
        "profile_suggestion_dismissals",
    }
)

_PROFILE_SECTION_TABLES = (
    "education_entries",
    "experience_entries",
    "skills",
    "projects",
    "certifications",
    "achievements",
    "preferred_locations",
    "profile_links",
)

# Career-profile deletion scope: every user-owned career record whose meaning
# depends on the career profile. Identity (users, sessions, oauth_identities)
# is never in this list.
_CAREER_PROFILE_TABLES = (
    "resume_metadata",
    "extraction_drafts",
    "profile_drafts",
    "reviewed_profile",
    "education_entries",
    "experience_entries",
    "skills",
    "projects",
    "certifications",
    "achievements",
    "preferred_locations",
    "profile_links",
    "targets",
    "profiles",
    "onboarding_answers",
    "diagnostic_attempts",
    "roadmap_items",
    "sources",
    "opportunities",
    "events",
    "applications",
    "mail_triage",
    "social_drafts",
    "diagnostic_sessions",
    "development_action_engagements",
    "profile_suggestion_dismissals",
)
