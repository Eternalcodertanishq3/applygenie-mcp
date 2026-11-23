"""Application tracking — SQLite database, stage timeline, interview notes, search indexing, and analytics."""

from applygenie.tracker.database import (
    get_connection,
    initialize_database,
    reset_database,
    SCHEMA_VERSION,
)
from applygenie.tracker.models import (
    ApplicationRecord,
    VALID_STATUSES,
    log_application,
    update_application_status,
    get_application,
    list_applications,
    search_applications,
    delete_application,
    log_application_stage,
    get_application_timeline,
    add_interview_note,
    get_interview_notes,
    update_interview_note,
    delete_interview_note,
    export_applications,
    import_applications,
)
from applygenie.tracker.analytics import (
    get_application_stats,
    get_weekly_application_velocity,
    get_response_time_metrics,
    get_full_analytics_dashboard,
)

__all__ = [
    # Database
    "get_connection",
    "initialize_database",
    "reset_database",
    "SCHEMA_VERSION",
    # Models & CRUD
    "ApplicationRecord",
    "VALID_STATUSES",
    "log_application",
    "update_application_status",
    "get_application",
    "list_applications",
    "search_applications",
    "delete_application",
    # Timeline
    "log_application_stage",
    "get_application_timeline",
    # Interview Notes
    "add_interview_note",
    "get_interview_notes",
    "update_interview_note",
    "delete_interview_note",
    # Export/Import
    "export_applications",
    "import_applications",
    # Analytics
    "get_application_stats",
    "get_weekly_application_velocity",
    "get_response_time_metrics",
    "get_full_analytics_dashboard",
]
