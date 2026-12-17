"""Application tracking models, timeline history, interview notes, and CRUD operations.

Provides functions to log, query, update, search (via FTS5), and export/import job applications.
"""

import csv
import io
import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from applygenie.tracker.database import get_connection, initialize_database

logger = logging.getLogger(__name__)


@dataclass
class ApplicationRecord:
    """Represents a tracked job application."""

    id: int | None = None
    company: str = ""
    role: str = ""
    portal: str | None = None
    url: str | None = None
    status: str = "applied"
    applied_at: str | None = None
    resume_used: str | None = None
    cover_letter_used: str | None = None
    custom_answers: dict[str, str] | None = None
    job_description: str | None = None
    notes: str | None = None
    salary_range: str | None = None
    location: str | None = None
    remote_type: str | None = None
    updated_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary, serializing nested objects."""
        d = asdict(self)
        if d.get("custom_answers") and isinstance(d["custom_answers"], dict):
            d["custom_answers"] = json.dumps(d["custom_answers"])
        return d


# Valid status transitions
VALID_STATUSES = {
    "applied",
    "screening",
    "interview",
    "technical",
    "offer",
    "rejected",
    "withdrawn",
    "accepted",
}


# ============================================================================
# 1. Application CRUD
# ============================================================================

def log_application(
    company: str,
    role: str,
    portal: str | None = None,
    url: str | None = None,
    resume_used: str | None = None,
    cover_letter_used: str | None = None,
    custom_answers: dict[str, str] | None = None,
    job_description: str | None = None,
    notes: str | None = None,
    salary_range: str | None = None,
    location: str | None = None,
    remote_type: str | None = None,
) -> int:
    """Log a new job application and initialize its timeline stage. Returns application ID."""
    initialize_database()

    custom_answers_json = json.dumps(custom_answers) if custom_answers else None

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO applications
                (company, role, portal, url, resume_used, cover_letter_used,
                 custom_answers, job_description, notes, salary_range, location, remote_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                company, role, portal, url, resume_used, cover_letter_used,
                custom_answers_json, job_description, notes, salary_range,
                location, remote_type,
            ),
        )
        app_id = cursor.lastrowid

        # Automatically log initial timeline stage
        conn.execute(
            """
            INSERT INTO application_timeline (application_id, stage, notes, changed_by)
            VALUES (?, 'applied', ?, 'system')
            """,
            (app_id, notes or "Application submitted"),
        )

        logger.info(f"Logged application #{app_id}: {role} at {company}")
        return app_id


def update_application_status(app_id: int, status: str, notes: str | None = None) -> str:
    """Update the status of an application and record the transition in timeline history."""
    if status not in VALID_STATUSES:
        return f"Invalid status '{status}'. Valid statuses: {', '.join(sorted(VALID_STATUSES))}"

    initialize_database()
    with get_connection() as conn:
        updates = ["status = ?", "updated_at = CURRENT_TIMESTAMP"]
        params: list[Any] = [status]

        if notes:
            updates.append("notes = COALESCE(notes || '\n' || ?, ?)")
            params.extend([notes, notes])

        params.append(app_id)
        cursor = conn.execute(
            f"UPDATE applications SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        if cursor.rowcount == 0:
            return f"Application #{app_id} not found."

        # Record in timeline
        conn.execute(
            """
            INSERT INTO application_timeline (application_id, stage, notes, changed_by)
            VALUES (?, ?, ?, 'user')
            """,
            (app_id, status, notes or f"Status changed to {status}"),
        )

        return f"Application #{app_id} status updated to '{status}'"


def get_application(app_id: int, include_timeline: bool = False, include_interviews: bool = False) -> dict[str, Any] | None:
    """Get a single application by ID with optional timeline and interview notes."""
    initialize_database()
    with get_connection() as conn:
        cursor = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,))
        row = cursor.fetchone()
        if not row:
            return None

        result = dict(row)
        if result.get("custom_answers"):
            try:
                result["custom_answers"] = json.loads(result["custom_answers"])
            except (json.JSONDecodeError, TypeError):
                pass

        if include_timeline:
            result["timeline"] = get_application_timeline(app_id)

        if include_interviews:
            result["interview_notes"] = get_interview_notes(app_id)

        return result


def list_applications(
    status: str | None = None,
    company: str | None = None,
    portal: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """List applications with optional filters."""
    initialize_database()
    conditions = []
    params: list[Any] = []

    if status:
        conditions.append("status = ?")
        params.append(status)
    if company:
        conditions.append("company LIKE ?")
        params.append(f"%{company}%")
    if portal:
        conditions.append("portal LIKE ?")
        params.append(f"%{portal}%")

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    params.extend([limit, offset])

    with get_connection() as conn:
        cursor = conn.execute(
            f"""
            SELECT * FROM applications
            {where_clause}
            ORDER BY applied_at DESC
            LIMIT ? OFFSET ?
            """,
            params,
        )
        return [dict(row) for row in cursor.fetchall()]


def search_applications(query: str, limit: int = 50) -> list[dict[str, Any]]:
    """Search applications using FTS5 full-text indexing, falling back safely to LIKE for symbol queries."""
    initialize_database()
    if not query or not query.strip():
        return list_applications(limit=limit)

    cleaned_query = query.strip()
    raw_tokens = cleaned_query.split()

    # Only use FTS5 when every token is plain alphanumeric/underscore (plus optional trailing '*')
    # and does not collapse into an ambiguous single-character wildcard like 'C++' -> '"C"*'.
    fts_terms: list[str] = []
    use_fts = True
    fts_reserved = {"and", "or", "not", "near"}
    for tok in raw_tokens:
        stripped_star = tok[:-1] if tok.endswith("*") else tok
        if not stripped_star or stripped_star.lower() in fts_reserved or not re.fullmatch(r"[A-Za-z0-9_]+", stripped_star):
            use_fts = False
            break
        fts_terms.append(f'"{stripped_star}"*')

    # 1. Try FTS5 search if safe
    if use_fts and fts_terms:
        try:
            fts_query = " ".join(fts_terms)
            with get_connection() as conn:
                cursor = conn.execute(
                    """
                    SELECT a.*, fts.rank
                    FROM applications a
                    JOIN applications_fts fts ON a.id = fts.rowid
                    WHERE applications_fts MATCH ?
                    ORDER BY fts.rank
                    LIMIT ?
                    """,
                    (fts_query, limit),
                )
                rows = cursor.fetchall()
                if rows:
                    results = []
                    for row in rows:
                        d = dict(row)
                        d.pop("rank", None)
                        results.append(d)
                    return results
        except Exception as e:
            logger.debug(f"FTS search error (falling back to LIKE): {e}")

    # 2. Parameterized LIKE search across all searchable columns (handles C++, C#, full-stack, etc.)
    pattern = f"%{cleaned_query}%"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT * FROM applications
            WHERE company LIKE ?
               OR role LIKE ?
               OR notes LIKE ?
               OR portal LIKE ?
               OR location LIKE ?
               OR job_description LIKE ?
               OR salary_range LIKE ?
            ORDER BY applied_at DESC
            LIMIT ?
            """,
            (pattern, pattern, pattern, pattern, pattern, pattern, pattern, limit),
        )
        return [dict(row) for row in cursor.fetchall()]


def delete_application(app_id: int) -> str:
    """Delete an application record and its cascaded timeline and notes."""
    initialize_database()
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        if cursor.rowcount == 0:
            return f"Application #{app_id} not found."
        return f"Application #{app_id} deleted."


# ============================================================================
# 2. Timeline & Stage Tracking
# ============================================================================

def log_application_stage(
    app_id: int,
    stage: str,
    notes: str | None = None,
    changed_by: str = "user",
) -> dict[str, Any]:
    """Record an application stage transition in the timeline."""
    initialize_database()
    with get_connection() as conn:
        # Verify application exists
        app = conn.execute("SELECT id, status FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not app:
            raise ValueError(f"Application #{app_id} not found.")

        cursor = conn.execute(
            """
            INSERT INTO application_timeline (application_id, stage, notes, changed_by)
            VALUES (?, ?, ?, ?)
            """,
            (app_id, stage, notes, changed_by),
        )
        timeline_id = cursor.lastrowid

        # Update application status if it corresponds to a standard status
        if stage in VALID_STATUSES:
            conn.execute(
                "UPDATE applications SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (stage, app_id),
            )

        row = conn.execute("SELECT * FROM application_timeline WHERE id = ?", (timeline_id,)).fetchone()
        return dict(row) if row else {}


def get_application_timeline(app_id: int) -> list[dict[str, Any]]:
    """Retrieve full chronological stage history for an application."""
    initialize_database()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT * FROM application_timeline
            WHERE application_id = ?
            ORDER BY timestamp ASC, id ASC
            """,
            (app_id,),
        )
        return [dict(row) for row in cursor.fetchall()]


# ============================================================================
# 3. Interview Stage Notes
# ============================================================================

def add_interview_note(
    app_id: int,
    round_name: str,
    notes: str | None = None,
    interviewer_name: str | None = None,
    interviewer_title: str | None = None,
    scheduled_at: str | None = None,
    feedback_rating: int | None = None,
    questions_asked: list[str] | str | None = None,
    follow_up_tasks: str | None = None,
) -> int:
    """Add detailed notes for an interview round."""
    initialize_database()
    if feedback_rating is not None and (
        not isinstance(feedback_rating, int) or isinstance(feedback_rating, bool) or feedback_rating < 1 or feedback_rating > 5
    ):
        raise ValueError(f"feedback_rating must be an integer between 1 and 5 (got {feedback_rating}).")

    questions_json = None
    if isinstance(questions_asked, list):
        questions_json = json.dumps(questions_asked)
    elif isinstance(questions_asked, str):
        questions_json = questions_asked

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO interview_notes
                (application_id, round_name, interviewer_name, interviewer_title,
                 scheduled_at, feedback_rating, notes, questions_asked, follow_up_tasks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                app_id, round_name, interviewer_name, interviewer_title,
                scheduled_at, feedback_rating, notes, questions_json, follow_up_tasks,
            ),
        )
        note_id = cursor.lastrowid

        # Also log to timeline
        conn.execute(
            """
            INSERT INTO application_timeline (application_id, stage, notes, changed_by)
            VALUES (?, ?, ?, 'interview_notes')
            """,
            (app_id, f"interview_{round_name}", notes or f"Notes added for {round_name}"),
        )

        return note_id


def get_interview_notes(app_id: int) -> list[dict[str, Any]]:
    """Get all interview notes recorded for an application."""
    initialize_database()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT * FROM interview_notes
            WHERE application_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (app_id,),
        )
        notes = []
        for row in cursor.fetchall():
            d = dict(row)
            if d.get("questions_asked"):
                try:
                    d["questions_asked"] = json.loads(d["questions_asked"])
                except (json.JSONDecodeError, TypeError):
                    pass
            notes.append(d)
        return notes


def update_interview_note(note_id: int, **kwargs) -> bool:
    """Update specific fields of an existing interview note."""
    initialize_database()
    allowed_keys = {
        "round_name", "interviewer_name", "interviewer_title", "scheduled_at",
        "feedback_rating", "notes", "questions_asked", "follow_up_tasks"
    }
    updates = []
    params = []
    for k, v in kwargs.items():
        if k in allowed_keys:
            updates.append(f"{k} = ?")
            if k == "questions_asked" and isinstance(v, list):
                params.append(json.dumps(v))
            else:
                params.append(v)

    if not updates:
        return False

    updates.append("updated_at = CURRENT_TIMESTAMP")
    params.append(note_id)

    with get_connection() as conn:
        conn.execute(f"UPDATE interview_notes SET {', '.join(updates)} WHERE id = ?", params)
        return True


def delete_interview_note(note_id: int) -> bool:
    """Delete an interview note by ID."""
    initialize_database()
    with get_connection() as conn:
        conn.execute("DELETE FROM interview_notes WHERE id = ?", (note_id,))
        return True


# ============================================================================
# 4. Export & Import (JSON & CSV)
# ============================================================================

def export_applications(
    filepath: str | Path | None = None,
    format: str = "json",
    include_timeline: bool = True,
    include_interviews: bool = True,
    status: str | None = None,
    company: str | None = None,
) -> str:
    """Export tracked applications (optionally filtered by status/company) with timeline and interview records."""
    initialize_database()
    apps = list_applications(status=status, company=company, limit=10000)

    if format.lower() == "csv":
        output = io.StringIO()
        fieldnames = [
            "id", "company", "role", "status", "portal", "url",
            "applied_at", "updated_at", "location", "remote_type", "salary_range", "notes"
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for a in apps:
            writer.writerow(a)
        content = output.getvalue()
    else:  # JSON (batch query inside single connection to avoid N+1 churn)
        timelines_by_app: dict[int, list[dict[str, Any]]] = {}
        notes_by_app: dict[int, list[dict[str, Any]]] = {}
        if apps and (include_timeline or include_interviews):
            app_ids = [a["id"] for a in apps]
            placeholders = ",".join("?" for _ in app_ids)
            with get_connection() as conn:
                if include_timeline:
                    t_rows = conn.execute(
                        f"SELECT * FROM application_timeline WHERE application_id IN ({placeholders}) ORDER BY timestamp ASC, id ASC",
                        app_ids,
                    ).fetchall()
                    for row in t_rows:
                        d = dict(row)
                        timelines_by_app.setdefault(d["application_id"], []).append(d)
                if include_interviews:
                    n_rows = conn.execute(
                        f"SELECT * FROM interview_notes WHERE application_id IN ({placeholders}) ORDER BY created_at DESC, id DESC",
                        app_ids,
                    ).fetchall()
                    for row in n_rows:
                        d = dict(row)
                        if d.get("questions_asked"):
                            try:
                                d["questions_asked"] = json.loads(d["questions_asked"])
                            except (json.JSONDecodeError, TypeError):
                                pass
                        notes_by_app.setdefault(d["application_id"], []).append(d)

        full_export = []
        for a in apps:
            app_id = a["id"]
            record = dict(a)
            if include_timeline:
                record["timeline"] = timelines_by_app.get(app_id, [])
            if include_interviews:
                record["interview_notes"] = notes_by_app.get(app_id, [])
            full_export.append(record)
        content = json.dumps(full_export, indent=2, default=str)

    if filepath:
        out_path = Path(filepath)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        return str(out_path)

    return content


def import_applications(
    filepath_or_data: str | Path | list[dict[str, Any]] | dict[str, Any],
    format: str = "json",
    merge_strategy: str = "skip_existing",
) -> dict[str, Any]:
    """Import applications from JSON or CSV into the tracker database."""
    initialize_database()
    raw_data: list[dict[str, Any]] = []

    # Parse input data
    if isinstance(filepath_or_data, Path) or (
        isinstance(filepath_or_data, str)
        and not filepath_or_data.lstrip().startswith(("{", "["))
        and "\n" not in filepath_or_data
        and (filepath_or_data.lower().endswith((".json", ".csv")) or Path(filepath_or_data).exists())
    ):
        p = Path(str(filepath_or_data))
        if not p.exists():
            raise FileNotFoundError(f"Import file not found: {filepath_or_data}")
        text = p.read_text(encoding="utf-8", errors="ignore")
        if p.suffix.lower() == ".csv" or format.lower() == "csv":
            reader = csv.DictReader(io.StringIO(text))
            raw_data = list(reader)
        else:
            raw_data = json.loads(text)
    elif isinstance(filepath_or_data, str):
        if format.lower() == "csv" or filepath_or_data.startswith("id,") or "company,role" in filepath_or_data:
            reader = csv.DictReader(io.StringIO(filepath_or_data))
            raw_data = list(reader)
        else:
            raw_data = json.loads(filepath_or_data)
    elif isinstance(filepath_or_data, list):
        raw_data = filepath_or_data
    elif isinstance(filepath_or_data, dict):
        raw_data = [filepath_or_data]

    if not isinstance(raw_data, list):
        raw_data = [raw_data]

    total = len(raw_data)
    imported = 0
    skipped = 0
    errors: list[str] = []

    for item in raw_data:
        try:
            company = item.get("company", "").strip()
            role = item.get("role", "").strip()
            if not company or not role:
                skipped += 1
                continue

            # Exact case-insensitive duplicate check (avoids LIKE prefix false positives and limit=10 cap)
            existing_match = None
            if merge_strategy == "skip_existing":
                with get_connection() as conn:
                    row = conn.execute(
                        "SELECT id FROM applications WHERE LOWER(company) = LOWER(?) AND LOWER(role) = LOWER(?) LIMIT 1",
                        (company, role),
                    ).fetchone()
                    if row:
                        existing_match = dict(row)

            if existing_match and merge_strategy == "skip_existing":
                skipped += 1
                continue

            # Insert application
            app_id = log_application(
                company=company,
                role=role,
                portal=item.get("portal"),
                url=item.get("url"),
                resume_used=item.get("resume_used"),
                cover_letter_used=item.get("cover_letter_used"),
                notes=item.get("notes"),
                salary_range=item.get("salary_range"),
                location=item.get("location"),
                remote_type=item.get("remote_type"),
            )

            # Import timeline if present (skip initial 'applied' entry already logged by log_application)
            timeline = item.get("timeline")
            status = item.get("status")
            if isinstance(timeline, list) and timeline:
                first_skipped = False
                for stage_entry in timeline:
                    if isinstance(stage_entry, dict) and stage_entry.get("stage"):
                        st_name = str(stage_entry["stage"]).strip()
                        if not first_skipped and st_name == "applied" and stage_entry.get("changed_by") == "system":
                            first_skipped = True
                            continue
                        log_application_stage(
                            app_id=app_id,
                            stage=st_name,
                            notes=stage_entry.get("notes"),
                            changed_by=stage_entry.get("changed_by", "import"),
                        )
            elif status and status != "applied" and status in VALID_STATUSES:
                update_application_status(app_id, status)

            if status and status in VALID_STATUSES:
                with get_connection() as conn:
                    conn.execute("UPDATE applications SET status = ? WHERE id = ?", (status, app_id))

            # Import interview notes if present
            interviews = item.get("interview_notes")
            if isinstance(interviews, list):
                for iv in interviews:
                    if isinstance(iv, dict) and iv.get("round_name"):
                        add_interview_note(
                            app_id=app_id,
                            round_name=iv["round_name"],
                            notes=iv.get("notes"),
                            interviewer_name=iv.get("interviewer_name"),
                            interviewer_title=iv.get("interviewer_title"),
                            feedback_rating=iv.get("feedback_rating"),
                            questions_asked=iv.get("questions_asked"),
                            follow_up_tasks=iv.get("follow_up_tasks"),
                        )

            imported += 1
        except Exception as e:
            errors.append(f"Row {item.get('company')} - {item.get('role')}: {e}")

    return {
        "status": "success",
        "total": total,
        "imported": imported,
        "skipped": skipped,
        "errors": errors,
    }
