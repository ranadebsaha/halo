"""Regression test for the request-local SQLite connection thread bug.

FastAPI's sync-generator dependency lifecycle can create the connection in one
AnyIO worker thread and use/close it in another. With check_same_thread=False
on the request-local connection, the exact
`sqlite3.ProgrammingError: SQLite objects created in a thread can only be used
in that same thread` cannot occur.
"""

import sqlite3
import threading

from app.db.migrations import migrate
from app.db.repository import Repository
from app.dependencies import get_db


def _make_conn(db_path):
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


def test_request_connection_usable_across_threads(tmp_path):
    db_path = tmp_path / "race.db"
    # create + migrate in the main thread
    conn = _make_conn(db_path)
    repo = Repository(conn)
    repo.ensure_user("ada@example.com", "Ada")
    conn.close()

    errors = []

    def worker():
        try:
            # use the SAME connection object from a second thread, then close it
            conn2 = _make_conn(db_path)
            repo2 = Repository(conn2)
            user = repo2.get_user_by_email("ada@example.com")
            assert user is not None and user["name"] == "Ada"
            repo2.add_target(user["id"], "role", "SWE")
            assert len(repo2.list_targets(user["id"])) == 1
            conn2.close()
        except sqlite3.ProgrammingError as error:  # the exact production bug
            errors.append(error)

    t = threading.Thread(target=worker)
    t.start()
    t.join()
    assert errors == [], f"SQLite thread exception occurred: {errors}"


def test_get_db_dependency_survives_cross_thread_use(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_AGENT_DB_PATH", str(tmp_path / "dep.db"))
    gen = get_db()
    conn = next(gen)  # created in this thread
    result = {}

    def worker():
        try:
            repo = Repository(conn)  # used in another thread
            repo.ensure_user("bob@example.com", "Bob")
            result["user"] = repo.get_user_by_email("bob@example.com")
        except sqlite3.ProgrammingError as error:
            result["error"] = error
        finally:
            try:
                conn.close()  # closed in the other thread
            except sqlite3.ProgrammingError as error:
                result["close_error"] = error

    t = threading.Thread(target=worker)
    t.start()
    t.join()
    assert "error" not in result and "close_error" not in result
    assert result["user"]["email"] == "bob@example.com"
    # generator cleanup must not raise after the cross-thread close
    try:
        next(gen)
    except StopIteration:
        pass
