"""Versioned schema migrations, applied transactionally on every connection."""

from __future__ import annotations

import sqlite3

MIGRATIONS: list[tuple[int, str, str]] = [
    (
        1,
        "core user-scoped tables",
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            headline TEXT,
            location TEXT,
            goal TEXT,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS onboarding_answers (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            answers_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS resume_metadata (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            file_name TEXT NOT NULL,
            file_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS targets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK (kind IN ('role', 'company')),
            value TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS diagnostic_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            answers_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS roadmap_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            source_url TEXT NOT NULL DEFAULT '',
            done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK (kind IN ('job', 'event', 'course', 'video', 'practice', 'other')),
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            organization TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('applied', 'shortlisted', 'coding-test', 'interview', 'selected', 'rejected')),
            url TEXT NOT NULL DEFAULT '',
            date TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS mail_triage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            status TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            message_ref TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS social_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            platform TEXT NOT NULL CHECK (platform IN ('linkedin', 'x')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        2,
        "server-owned mock sessions, opportunities, events",
        """
        CREATE TABLE IF NOT EXISTS mock_sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            organization TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL CHECK (kind IN ('job', 'hackathon', 'seminar', 'workshop', 'other')),
            status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'applied', 'closed')),
            url TEXT NOT NULL DEFAULT '',
            date TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            start TEXT NOT NULL,
            end TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            url TEXT NOT NULL DEFAULT '',
            reminder_minutes INTEGER NOT NULL DEFAULT 1440,
            created_at TEXT NOT NULL
        );
        """,
    ),
    (
        3,
        "resume metadata extraction status (metadata only, never file content)",
        """
        ALTER TABLE resume_metadata ADD COLUMN extraction_status TEXT NOT NULL DEFAULT 'pending'
            CHECK (extraction_status IN ('pending', 'mock-extracted'));
        """,
    ),
    (
        4,
        "rotating hash-only sessions, Google OAuth identities, one-time OAuth states",
        """
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS oauth_identities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            provider TEXT NOT NULL DEFAULT 'google',
            sub TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (provider, sub)
        );
        CREATE TABLE IF NOT EXISTS oauth_states (
            state_hash TEXT PRIMARY KEY,
            verifier_hash TEXT NOT NULL,
            nonce TEXT NOT NULL,
            next_path TEXT NOT NULL DEFAULT '/dashboard',
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            consumed_at TEXT
        );
        """,
    ),
    (
        5,
        "rename oauth_states.verifier_hash to temp_verifier (server-only, short-lived, deleted with the state)",
        """
        ALTER TABLE oauth_states RENAME COLUMN verifier_hash TO temp_verifier;
        """,
    ),
    (
        6,
        "add work_mode and preparation_focus to profiles (Task 6 target workspace)",
        """
        ALTER TABLE profiles ADD COLUMN work_mode TEXT;
        ALTER TABLE profiles ADD COLUMN preparation_focus TEXT;
        """,
    ),
    (
        7,
        "roadmap items reference a user-owned source record (Task 9); legacy rows keep source_url untouched",
        """
        ALTER TABLE roadmap_items ADD COLUMN source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL;
        """,
    ),
    (
        8,
        "versioned server-owned onboarding state (Task 14); backfill from persisted evidence only: "
        "a user with saved non-empty onboarding answers completed the current version, everyone else starts in progress",
        """
        CREATE TABLE IF NOT EXISTS onboarding_state (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            step TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed')),
            completed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        INSERT INTO onboarding_state (user_id, version, step, status, completed_at, created_at, updated_at)
        SELECT u.id,
               1,
               'profile',
               CASE WHEN a.user_id IS NOT NULL AND a.answers_json != '{}' THEN 'completed' ELSE 'in_progress' END,
               CASE WHEN a.user_id IS NOT NULL AND a.answers_json != '{}' THEN a.updated_at ELSE NULL END,
               u.created_at,
               COALESCE(a.updated_at, u.created_at)
        FROM users u LEFT JOIN onboarding_answers a ON a.user_id = u.id
        WHERE NOT EXISTS (SELECT 1 FROM onboarding_state s WHERE s.user_id = u.id);
        """,
    ),
    (
        9,
        "Task 15 profile sections + reviewed-profile metadata; profiles gains full_name/experience_level; "
        "onboarding v1 rows migrate to v2 (completed stays completed at the last step, in-progress restarts at 'resume')",
        """
        CREATE TABLE IF NOT EXISTS education_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            institution TEXT NOT NULL,
            degree TEXT,
            branch TEXT,
            start_year TEXT,
            end_year TEXT,
            grade TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS experience_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK (kind IN ('employment', 'internship')),
            organization TEXT NOT NULL,
            role TEXT NOT NULL,
            location TEXT,
            start_date TEXT,
            end_date TEXT,
            is_current INTEGER NOT NULL DEFAULT 0,
            description TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            value TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            description TEXT,
            technologies TEXT,
            url TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS certifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            issuer TEXT,
            issue_date TEXT,
            url TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            description TEXT,
            date TEXT,
            url TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS preferred_locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            value TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS profile_drafts (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            draft_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS reviewed_profile (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            reviewed_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        ALTER TABLE profiles ADD COLUMN full_name TEXT;
        ALTER TABLE profiles ADD COLUMN experience_level TEXT
            CHECK (experience_level IS NULL OR experience_level IN ('fresher', 'experienced'));
        UPDATE onboarding_state SET version = 2, step = CASE WHEN status = 'completed' THEN 'review' ELSE 'resume' END, completed_at = CASE WHEN status = 'completed' THEN completed_at ELSE NULL END WHERE version = 1;
        """,
    ),
    (
        10,
        "Task 16 resume ingestion: one server-owned extraction draft per user, profile links, and "
        "resume_metadata.extraction_status gains 'extracted' (table rebuilt; no other table references it)",
        """
        CREATE TABLE IF NOT EXISTS extraction_drafts (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            run_id TEXT NOT NULL,
            resume_file_name TEXT NOT NULL,
            resume_file_type TEXT NOT NULL,
            resume_size_bytes INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'ready' CHECK (status IN ('ready', 'expired')),
            parser_version TEXT NOT NULL,
            schema_version TEXT NOT NULL,
            mock INTEGER NOT NULL DEFAULT 0,
            draft_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS profile_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            label TEXT NOT NULL,
            url TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE resume_metadata_v10 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            file_name TEXT NOT NULL,
            file_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            extraction_status TEXT NOT NULL DEFAULT 'pending'
                CHECK (extraction_status IN ('pending', 'mock-extracted', 'extracted')),
            created_at TEXT NOT NULL
        );
        INSERT INTO resume_metadata_v10 (id, user_id, file_name, file_type, size_bytes, extraction_status, created_at)
        SELECT id, user_id, file_name, file_type, size_bytes, extraction_status, created_at FROM resume_metadata;
        DROP TABLE resume_metadata;
        ALTER TABLE resume_metadata_v10 RENAME TO resume_metadata;
        """,
    ),
    (
        11,
        "Task 17 adaptive diagnostic: versioned question bank + rubrics (seeded v1), "
        "per-user diagnostic sessions and answers",
        """
        CREATE TABLE IF NOT EXISTS diagnostic_question_bank (
            version INTEGER NOT NULL,
            mode TEXT NOT NULL CHECK (mode IN ('career_discovery', 'goal_diagnostic')),
            question_id TEXT NOT NULL,
            ord INTEGER NOT NULL,
            prompt TEXT NOT NULL,
            answer_mode TEXT NOT NULL CHECK (answer_mode IN ('text', 'code')),
            dimension TEXT NOT NULL,
            condition_json TEXT,
            PRIMARY KEY (version, mode, question_id)
        );
        CREATE TABLE IF NOT EXISTS diagnostic_rubrics (
            version INTEGER NOT NULL,
            mode TEXT NOT NULL CHECK (mode IN ('career_discovery', 'goal_diagnostic')),
            dimensions_json TEXT NOT NULL,
            PRIMARY KEY (version, mode)
        );
        CREATE TABLE IF NOT EXISTS diagnostic_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            mode TEXT NOT NULL CHECK (mode IN ('career_discovery', 'goal_diagnostic')),
            target_role TEXT,
            question_set_version INTEGER NOT NULL,
            rubric_version INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'completed')),
            integrity_affirmed INTEGER NOT NULL DEFAULT 0,
            integrity_affirmed_at TEXT,
            confirmed_goal TEXT,
            market_context_json TEXT,
            result_json TEXT,
            started_at TEXT NOT NULL,
            completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS diagnostic_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES diagnostic_sessions(id) ON DELETE CASCADE,
            question_id TEXT NOT NULL,
            answer TEXT NOT NULL,
            answer_mode TEXT NOT NULL CHECK (answer_mode IN ('text', 'code')),
            answered_at TEXT NOT NULL,
            UNIQUE (session_id, question_id)
        );
        INSERT INTO diagnostic_question_bank (version, mode, question_id, ord, prompt, answer_mode, dimension, condition_json) VALUES
        (1, 'goal_diagnostic', 'q_gd_1', 1, 'Describe a time you debugged a {role} task with no clear cause. What was your process?', 'text', 'problem_solving', NULL),
        (1, 'goal_diagnostic', 'q_gd_2', 2, 'Explain a {role} concept you recently learned to someone non-technical.', 'text', 'communication', NULL),
        (1, 'goal_diagnostic', 'q_gd_3', 3, 'A {role} task is blocked on a decision you do not own. What do you do in the first 24 hours?', 'text', 'ownership', NULL),
        (1, 'goal_diagnostic', 'q_gd_4', 4, 'Paste a short code snippet (any language) you wrote or reviewed for a {role}-related task and explain one decision in it.', 'code', 'technical_depth', '{"depends_on": "q_gd_1", "contains_any": ["code", "bug", "error", "debug", "stack", "test"]}'),
        (1, 'goal_diagnostic', 'q_gd_5', 5, 'Plan your next two weeks of preparation for a {role} role using only resources you already have.', 'text', 'planning', '{"depends_on": "q_gd_3", "contains_any": ["escalat", "manager", "lead", "ask", "talk", "stakeholder"]}'),
        (1, 'goal_diagnostic', 'q_gd_6', 6, 'Write a short function, query, or script that solves a small {role}-related task and note its edge cases.', 'code', 'technical_depth', '{"depends_on": "q_gd_1", "contains_any": ["data", "sql", "query", "api", "script", "python"]}'),
        (1, 'goal_diagnostic', 'q_gd_7', 7, 'Your {role} work is criticized in review. Walk through how you respond, with a concrete example.', 'text', 'communication', '{"depends_on": "q_gd_2", "contains_any": ["example", "analogy", "story", "explained"]}'),
        (1, 'goal_diagnostic', 'q_gd_8', 8, 'Tell me about a time you changed your approach after receiving feedback.', 'text', 'problem_solving', '{"depends_on": "q_gd_3", "contains_any": ["stuck", "blocked", "unclear", "changed"]}'),
        (1, 'career_discovery', 'q_cd_1', 1, 'Which tasks in your coursework, projects, or work have you enjoyed most? Describe one concretely.', 'text', 'interests', NULL),
        (1, 'career_discovery', 'q_cd_2', 2, 'What do teammates, teachers, or managers usually ask your help with?', 'text', 'strengths_evidence', NULL),
        (1, 'career_discovery', 'q_cd_3', 3, 'Describe one project or task you completed end-to-end. What was your specific contribution?', 'text', 'experience_evidence', NULL),
        (1, 'career_discovery', 'q_cd_4', 4, 'Which constraints matter to you in a career (location, work mode, pace, team size)?', 'text', 'constraints_preferences', NULL),
        (1, 'career_discovery', 'q_cd_5', 5, 'Paste or describe a small piece of code or a technical artifact you are proud of, and explain it.', 'code', 'technical_affinity', '{"depends_on": "q_cd_1", "contains_any": ["code", "program", "build", "software", "app", "script", "system"]}'),
        (1, 'career_discovery', 'q_cd_6', 6, 'Describe a time you explained something complex to a group. What worked?', 'text', 'interests', '{"depends_on": "q_cd_1", "contains_any": ["design", "write", "communicat", "present", "teach", "people"]}'),
        (1, 'career_discovery', 'q_cd_7', 7, 'Describe a time you coordinated with others to finish something on a deadline.', 'text', 'experience_evidence', '{"depends_on": "q_cd_3", "contains_any": ["team", "led", "organiz", "coordinat", "managed"]}'),
        (1, 'career_discovery', 'q_cd_8', 8, 'Write a short script or query that processes data you care about.', 'code', 'technical_affinity', '{"depends_on": "q_cd_3", "contains_any": ["data", "sql", "analysis", "excel", "python", "script", "automat"]}'),
        (1, 'career_discovery', 'q_cd_9', 9, 'How do you feel about relocating or commuting for work? What arrangement would suit you?', 'text', 'constraints_preferences', '{"depends_on": "q_cd_4", "contains_any": ["remote", "anywhere", "city", "relocat", "commut", "flexible", "hybrid"]}');
        INSERT INTO diagnostic_rubrics (version, mode, dimensions_json) VALUES
        (1, 'goal_diagnostic', '[{"key": "problem_solving", "label": "Problem solving", "question_ids": ["q_gd_1", "q_gd_8"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "technical_depth", "label": "Technical depth", "question_ids": ["q_gd_4", "q_gd_6"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "communication", "label": "Communication", "question_ids": ["q_gd_2", "q_gd_7"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "ownership", "label": "Ownership", "question_ids": ["q_gd_3"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "planning", "label": "Planning", "question_ids": ["q_gd_5"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}]'),
        (1, 'career_discovery', '[{"key": "interests", "label": "Interests", "question_ids": ["q_cd_1", "q_cd_6"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "strengths_evidence", "label": "Strengths evidence", "question_ids": ["q_cd_2"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "experience_evidence", "label": "Experience evidence", "question_ids": ["q_cd_3", "q_cd_7"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "constraints_preferences", "label": "Constraints and preferences", "question_ids": ["q_cd_4", "q_cd_9"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}, {"key": "technical_affinity", "label": "Technical affinity", "question_ids": ["q_cd_5", "q_cd_8"], "rule": "evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension."}]');
        """,
    ),
    (
        12,
        "Task 19 grounded development actions: one user-scoped engagement row per action id "
        "(save/attend/participate states). action_type and state carry no CHECK constraint so the "
        "action taxonomy can extend without a migration; the service validates both fail-loud.",
        """
        CREATE TABLE IF NOT EXISTS development_action_engagements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            action_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            state TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (user_id, action_id)
        );
        """,
    ),
    (
        13,
        "Task 20 unified activity: user-scoped dismissals for derived profile-update suggestions. "
        "Suggestions themselves are derived from persisted evidence, never stored, so only the "
        "user's explicit dismissal is recorded.",
        """
        CREATE TABLE IF NOT EXISTS profile_suggestion_dismissals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            suggestion_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (user_id, suggestion_id)
        );
        """,
    ),
    (
        14,
        "Live diagnostic questions: model-generated questions for a session are "
        "stored on the session row (bank sessions keep questions_json NULL).",
        """
        ALTER TABLE diagnostic_sessions ADD COLUMN questions_json TEXT;
        """,
    ),
    (
        15,
        "Diagnostic evidence rule: a recorded answer counts at any length "
        "(a full thought is evidenced, a fragment partially), replacing the "
        "120-character threshold in the seeded rubric text.",
        """
        UPDATE diagnostic_rubrics
        SET dimensions_json = replace(
            dimensions_json,
            'evidenced = at least one recorded answer for this dimension with at least 120 characters; partially_evidenced = answered but shorter; not_evidenced = no recorded answer for this dimension.',
            'evidenced = a recorded answer for this dimension that states a full thought (five or more words), whatever its character length; partially_evidenced = answered only in a fragment; not_evidenced = no recorded answer for this dimension.'
        );
        """,
    ),
]


def migrate(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )
    applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    for version, name, sql in MIGRATIONS:
        if version in applied:
            continue
        with conn:
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (version, name, _now()),
            )
    conn.commit()


def _now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()
