"""SQLite database setup and management for application tracking.

Handles database creation, schema migrations (FTS5 search indexing, timeline tracking,
interview stage notes), and connection pooling.
"""

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from applygenie.config import DATABASE_PATH

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2

SCHEMA_SQL = """
-- Applications log
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    portal TEXT,
    url TEXT,
    status TEXT DEFAULT 'applied',
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resume_used TEXT,
    cover_letter_used TEXT,
    custom_answers TEXT,
    job_description TEXT,
    notes TEXT,
    salary_range TEXT,
    location TEXT,
    remote_type TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Application stage history / timeline
CREATE TABLE IF NOT EXISTS application_timeline (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    notes TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT DEFAULT 'user'
);

-- Interview stage notes & interview rounds
CREATE TABLE IF NOT EXISTS interview_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    round_name TEXT NOT NULL,
    interviewer_name TEXT,
    interviewer_title TEXT,
    scheduled_at TIMESTAMP,
    feedback_rating INTEGER,
    notes TEXT,
    questions_asked TEXT,
    follow_up_tasks TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Interview practice sessions
CREATE TABLE IF NOT EXISTS interview_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER REFERENCES applications(id),
    session_type TEXT NOT NULL,
    difficulty TEXT DEFAULT 'medium',
    questions TEXT,
    answers TEXT,
    scores TEXT,
    feedback TEXT,
    duration_minutes REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Custom answers bank (reusable across applications)
CREATE TABLE IF NOT EXISTS answer_bank (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_pattern TEXT NOT NULL,
    answer_text TEXT NOT NULL,
    company TEXT,
    times_used INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Schema versioning
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Core indexes
CREATE INDEX IF NOT EXISTS idx_applications_company ON applications(company);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_applications_applied_at ON applications(applied_at);
CREATE INDEX IF NOT EXISTS idx_timeline_app_id ON application_timeline(application_id);
CREATE INDEX IF NOT EXISTS idx_timeline_timestamp ON application_timeline(timestamp);
CREATE INDEX IF NOT EXISTS idx_timeline_stage ON application_timeline(stage);
CREATE INDEX IF NOT EXISTS idx_interview_notes_app_id ON interview_notes(application_id);
CREATE INDEX IF NOT EXISTS idx_interview_sessions_app_id ON interview_sessions(application_id);
CREATE INDEX IF NOT EXISTS idx_answer_bank_pattern ON answer_bank(question_pattern);
"""

# FTS5 Setup SQL (kept separate so it can be applied with fallback if FTS5 not compiled)
FTS_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS applications_fts USING fts5(
    company,
    role,
    portal,
    location,
    salary_range,
    notes,
    job_description,
    content='applications',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS applications_ai AFTER INSERT ON applications BEGIN
    INSERT INTO applications_fts(rowid, company, role, portal, location, salary_range, notes, job_description)
    VALUES (new.id, new.company, new.role, new.portal, new.location, new.salary_range, new.notes, new.job_description);
END;

CREATE TRIGGER IF NOT EXISTS applications_ad AFTER DELETE ON applications BEGIN
    INSERT INTO applications_fts(applications_fts, rowid, company, role, portal, location, salary_range, notes, job_description)
    VALUES ('delete', old.id, old.company, old.role, old.portal, old.location, old.salary_range, old.notes, old.job_description);
END;

CREATE TRIGGER IF NOT EXISTS applications_au AFTER UPDATE ON applications BEGIN
    INSERT INTO applications_fts(applications_fts, rowid, company, role, portal, location, salary_range, notes, job_description)
    VALUES ('delete', old.id, old.company, old.role, old.portal, old.location, old.salary_range, old.notes, old.job_description);
    INSERT INTO applications_fts(rowid, company, role, portal, location, salary_range, notes, job_description)
    VALUES (new.id, new.company, new.role, new.portal, new.location, new.salary_range, new.notes, new.job_description);
END;
"""


@contextmanager
def get_connection():
    """Get a database connection with automatic commit/rollback."""
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


_initialized: bool = False
_initialized_path: Path | None = None
_fts_available: bool = True


def initialize_database(force: bool = False) -> None:
    """Create the database and tables if they don't exist.
    
    Uses cached flag _initialized to avoid re-executing full DDL on every single read/write call.
    """
    global _initialized, _initialized_path, _fts_available
    if _initialized and not force and _initialized_path == DATABASE_PATH and DATABASE_PATH.exists():
        return

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)

        # Check and record schema version
        cursor = conn.execute("SELECT MAX(version) FROM schema_version")
        row = cursor.fetchone()
        current_version = row[0] if row[0] is not None else 0

        # Attempt FTS5 virtual table initialization
        try:
            conn.executescript(FTS_SQL)
            _fts_available = True
        except Exception as e:
            logger.warning(f"FTS5 virtual table setup skipped (falling back to standard indexing): {e}")
            _fts_available = False

        if current_version < SCHEMA_VERSION:
            # If migrating from v1, sync existing applications to FTS table and timeline
            if _fts_available:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO applications_fts(rowid, company, role, portal, location, salary_range, notes, job_description)
                        SELECT id, company, role, portal, location, salary_range, notes, job_description FROM applications
                        """
                    )
                except Exception as e:
                    logger.debug(f"FTS sync note: {e}")

            # Populate timeline for existing applications if empty
            try:
                conn.execute(
                    """
                    INSERT INTO application_timeline (application_id, stage, notes, timestamp)
                    SELECT id, status, COALESCE(notes, 'Initial application logged'), applied_at
                    FROM applications
                    WHERE id NOT IN (SELECT DISTINCT application_id FROM application_timeline)
                    """
                )
            except Exception as e:
                logger.debug(f"Timeline sync note: {e}")

            conn.execute(
                "INSERT INTO schema_version (version) VALUES (?)",
                (SCHEMA_VERSION,),
            )
            logger.info(f"Database initialized and upgraded to schema version {SCHEMA_VERSION}")
        else:
            logger.debug(f"Database already at schema version {current_version}")

    _initialized = True
    _initialized_path = DATABASE_PATH


def reset_database() -> None:
    """Drop and recreate all tables. USE WITH CAUTION."""
    global _initialized, _initialized_path
    _initialized = False
    _initialized_path = None
    if DATABASE_PATH.exists():
        DATABASE_PATH.unlink()
    initialize_database(force=True)
    logger.warning("Database has been reset.")
