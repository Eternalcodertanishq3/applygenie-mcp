"""Application tracking models, timeline history, interview notes, and CRUD operations.

Provides functions to log, query, update, search (via FTS5), and export/import job applications.
"""

import csv
import io
import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from applygenie.tracker.database import _fts_available, get_connection, initialize_database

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
        conn.execute(
            f"UPDATE applications SET {', '.join(updates)} WHERE id = ?",
            params,
        )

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
    """Search applications using FTS5 full-text indexing, falling back to LIKE."""
    initialize_database()
    if not query or not query.strip():
        return list_applications(limit=limit)

    cleaned_query = query.strip()

    # 1. Try FTS5 search if available
    try:
        # Prepare FTS query: sanitize and append wildcard for prefix matching
        # Split terms and format: term*
        terms = [re.sub(r"[^\w]", "", t) for t in cleaned_query.split() if re.sub(r"[^\w]", "", t)]
        if terms:
            fts_query = " ".join(f'"{t}"*' for t in terms)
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

    # 2. Fallback to LIKE pattern search
    pattern = f"%{cleaned_query}%"
    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT * FROM applications
            WHERE company LIKE ? OR role LIKE ? OR notes LIKE ? OR portal LIKE ? OR location LIKE ?
            ORDER BY applied_at DESC
            LIMIT ?
            """,
            (pattern, pattern, pattern, pattern, pattern, limit),
        )
        return [dict(row) for row in cursor.fetchall()]


def delete_application(app_id: int) -> str:
    """Delete an application record and its cascaded timeline and notes."""
    initialize_database()
    with get_connection() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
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
) -> str:
    """Export tracked applications with timeline and interview records to JSON or CSV."""
    initialize_database()
    apps = list_applications(limit=10000)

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
    else:  # JSON
        full_export = []
        for a in apps:
            app_id = a["id"]
            record = dict(a)
            if include_timeline:
                record["timeline"] = get_application_timeline(app_id)
            if include_interviews:
                record["interview_notes"] = get_interview_notes(app_id)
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
    if isinstance(filepath_or_data, (str, Path)) and Path(str(filepath_or_data)).exists():
        p = Path(str(filepath_or_data))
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

            # Check existing
            existing_match = None
            if merge_strategy == "skip_existing":
                existing = list_applications(company=company, limit=10)
                for ex in existing:
                    if ex["role"].lower() == role.lower():
                        existing_match = ex
                        break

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

            # Update status if present
            status = item.get("status")
            if status and status != "applied" and status in VALID_STATUSES:
                update_application_status(app_id, status)

            # Import timeline if present
            timeline = item.get("timeline")
            if isinstance(timeline, list):
                for stage_entry in timeline:
                    if isinstance(stage_entry, dict) and stage_entry.get("stage"):
                        log_application_stage(
                            app_id=app_id,
                            stage=stage_entry["stage"],
                            notes=stage_entry.get("notes"),
                            changed_by=stage_entry.get("changed_by", "import"),
                        )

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
