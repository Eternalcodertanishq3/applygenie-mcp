"""Application analytics, conversion rate funnel, weekly velocity, and response time metrics.

Provides deep insights into job search velocity, conversion bottlenecks, portal ROI,
and application response durations.
"""

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from applygenie.tracker.database import get_connection, initialize_database

logger = logging.getLogger(__name__)


def _parse_ts(ts_val: Any) -> datetime | None:
    """Parse SQLite timestamp string or datetime object into datetime."""
    if not ts_val:
        return None
    if isinstance(ts_val, datetime):
        return ts_val

    ts_str = str(ts_val).strip()
    # Replace space with T if needed
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(ts_str, fmt)
        except ValueError:
            continue
    return None


def get_application_stats() -> dict[str, Any]:
    """Calculate aggregate statistics and funnel conversion rates across all job applications."""
    initialize_database()

    with get_connection() as conn:
        total_count = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]

        if total_count == 0:
            return {
                "total_applications": 0,
                "active_applications": 0,
                "closed_applications": 0,
                "status_breakdown": {},
                "portal_breakdown": {},
                "funnel_conversion": {
                    "applied_to_screening_rate": "0.0%",
                    "screening_to_interview_rate": "0.0%",
                    "interview_to_offer_rate": "0.0%",
                    "offer_to_accepted_rate": "0.0%",
                    "overall_applied_to_offer_rate": "0.0%",
                    "rejection_rate": "0.0%",
                },
                "interview_rate": "0.0%",
                "offer_rate": "0.0%",
                "top_companies": [],
                "top_performing_portals": [],
            }

        # Status breakdown
        status_cursor = conn.execute(
            """
            SELECT status, COUNT(*) as count
            FROM applications
            GROUP BY status
            ORDER BY count DESC
            """
        )
        status_breakdown = {row["status"]: row["count"] for row in status_cursor.fetchall()}

        # Portal breakdown
        portal_cursor = conn.execute(
            """
            SELECT COALESCE(portal, 'Unknown') as portal_name, COUNT(*) as count
            FROM applications
            GROUP BY portal_name
            ORDER BY count DESC
            """
        )
        portal_breakdown = {row["portal_name"]: row["count"] for row in portal_cursor.fetchall()}

        # Success & Funnel counts from application_timeline history if available
        timeline_funnel_cursor = conn.execute(
            """
            SELECT 
                COUNT(DISTINCT CASE WHEN stage = 'screening' THEN application_id END) as screened,
                COUNT(DISTINCT CASE WHEN stage IN ('interview', 'technical') THEN application_id END) as interviewed,
                COUNT(DISTINCT CASE WHEN stage IN ('offer', 'accepted') THEN application_id END) as offered,
                COUNT(DISTINCT CASE WHEN stage = 'accepted' THEN application_id END) as accepted
            FROM application_timeline
            """
        )
        row = timeline_funnel_cursor.fetchone()
        t_screened = row["screened"] if row else 0
        t_interviewed = row["interviewed"] if row else 0
        t_offered = row["offered"] if row else 0
        t_accepted = row["accepted"] if row else 0

        applied_count = total_count

        # Count apps that reached screening either in timeline or current status
        screening_count = max(
            t_screened,
            sum(status_breakdown.get(st, 0) for st in ("screening", "interview", "technical", "offer", "accepted"))
        )

        # Count apps that reached interview
        interview_count = max(
            t_interviewed,
            sum(status_breakdown.get(st, 0) for st in ("interview", "technical", "offer", "accepted"))
        )

        # Count apps that reached offer
        offer_count = max(
            t_offered,
            status_breakdown.get("offer", 0) + status_breakdown.get("accepted", 0)
        )

        accepted_count = max(t_accepted, status_breakdown.get("accepted", 0))
        rejected_count = status_breakdown.get("rejected", 0)
        withdrawn_count = status_breakdown.get("withdrawn", 0)

        active_count = total_count - (rejected_count + withdrawn_count + accepted_count)
        closed_count = rejected_count + withdrawn_count + accepted_count

        # Rates
        interview_rate = f"{(interview_count / total_count * 100):.1f}%"
        offer_rate = f"{(offer_count / total_count * 100):.1f}%"
        rejection_rate = f"{(rejected_count / total_count * 100):.1f}%"

        applied_to_screen = f"{(screening_count / applied_count * 100):.1f}%" if applied_count > 0 else "0.0%"
        screen_to_interview = f"{(interview_count / max(screening_count, 1) * 100):.1f}%" if screening_count > 0 else "0.0%"
        interview_to_offer = f"{(offer_count / max(interview_count, 1) * 100):.1f}%" if interview_count > 0 else "0.0%"
        offer_to_accepted = f"{(accepted_count / max(offer_count, 1) * 100):.1f}%" if offer_count > 0 else "0.0%"

        # Portal performance ranking (credit portals for any positive milestone reached, even if later rejected)
        portal_perf_cursor = conn.execute(
            """
            SELECT 
                COALESCE(a.portal, 'Unknown') as portal_name,
                COUNT(DISTINCT a.id) as total,
                COUNT(DISTINCT CASE
                    WHEN a.status IN ('interview', 'technical', 'screening', 'offer', 'accepted')
                      OR t.stage IN ('interview', 'technical', 'screening', 'offer', 'accepted')
                    THEN a.id
                END) as positive_responses
            FROM applications a
            LEFT JOIN application_timeline t ON t.application_id = a.id
            GROUP BY portal_name
            HAVING total >= 1
            ORDER BY positive_responses DESC, total DESC
            LIMIT 5
            """
        )
        top_portals = []
        for row in portal_perf_cursor.fetchall():
            tot = row["total"]
            pos = row["positive_responses"]
            top_portals.append({
                "portal": row["portal_name"],
                "total_applied": tot,
                "interviews": pos,
                "success_rate": f"{(pos / tot * 100):.1f}%" if tot > 0 else "0.0%",
            })

        # Top companies applied to
        comp_cursor = conn.execute(
            """
            SELECT company, COUNT(*) as count
            FROM applications
            GROUP BY company
            ORDER BY count DESC
            LIMIT 5
            """
        )
        top_companies = [dict(row) for row in comp_cursor.fetchall()]

        return {
            "total_applications": total_count,
            "active_applications": max(active_count, 0),
            "closed_applications": closed_count,
            "status_breakdown": status_breakdown,
            "portal_breakdown": portal_breakdown,
            "funnel_conversion": {
                "applied_count": applied_count,
                "screening_count": screening_count,
                "interview_count": interview_count,
                "offer_count": offer_count,
                "accepted_count": accepted_count,
                "applied_to_screening_rate": applied_to_screen,
                "screening_to_interview_rate": screen_to_interview,
                "interview_to_offer_rate": interview_to_offer,
                "offer_to_accepted_rate": offer_to_accepted,
                "overall_applied_to_offer_rate": offer_rate,
                "rejection_rate": rejection_rate,
            },
            "interview_rate": interview_rate,
            "offer_rate": offer_rate,
            "top_companies": top_companies,
            "top_performing_portals": top_portals,
        }


def get_weekly_application_velocity(weeks: int = 12) -> list[dict[str, Any]]:
    """Get weekly application submissions, progression counts, and velocity trends."""
    initialize_database()

    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT 
                strftime('%Y-%W', a.applied_at) as week,
                COUNT(DISTINCT a.id) as count,
                COUNT(DISTINCT CASE
                    WHEN a.status IN ('interview', 'technical', 'screening', 'offer', 'accepted')
                      OR t.stage IN ('interview', 'technical', 'screening', 'offer', 'accepted')
                    THEN a.id
                END) as positive_responses
            FROM applications a
            LEFT JOIN application_timeline t ON t.application_id = a.id
            WHERE a.applied_at >= datetime('now', '-' || ? || ' days')
            GROUP BY week
            ORDER BY week DESC
            LIMIT ?
            """,
            (weeks * 7, weeks),
        )
        rows = [dict(row) for row in cursor.fetchall()]

        # Compute week-over-week velocity change %
        for i in range(len(rows)):
            if i + 1 < len(rows):
                prev_count = rows[i + 1]["count"]
                curr_count = rows[i]["count"]
                if prev_count > 0:
                    change_pct = round(((curr_count - prev_count) / prev_count) * 100, 1)
                    rows[i]["velocity_change"] = f"{change_pct:+0.1f}%"
                else:
                    rows[i]["velocity_change"] = "+100.0%"
            else:
                rows[i]["velocity_change"] = "N/A"

        return rows


def get_response_time_metrics() -> dict[str, Any]:
    """Calculate average and median response times, milestone durations, and stagnant applications."""
    initialize_database()
    with get_connection() as conn:
        apps = [dict(r) for r in conn.execute("SELECT * FROM applications ORDER BY applied_at DESC LIMIT 1000").fetchall()]
        if not apps:
            return {
                "average_response_days": 0.0,
                "median_response_days": 0.0,
                "average_time_to_interview_days": 0.0,
                "average_time_to_offer_days": 0.0,
                "average_time_to_rejection_days": 0.0,
                "portal_response_times": {},
                "stagnant_applications_count": 0,
                "stagnant_applications": [],
            }
        app_ids = [a["id"] for a in apps]
        placeholders = ",".join("?" for _ in app_ids)
        timeline_rows = conn.execute(
            f"SELECT * FROM application_timeline WHERE application_id IN ({placeholders}) ORDER BY timestamp ASC, id ASC",
            app_ids,
        ).fetchall()

    timelines_by_app: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in timeline_rows:
        d = dict(row)
        timelines_by_app[d["application_id"]].append(d)

    response_durations: list[float] = []
    interview_durations: list[float] = []
    offer_durations: list[float] = []
    rejection_durations: list[float] = []
    portal_durations: dict[str, list[float]] = defaultdict(list)
    stagnant_apps: list[dict[str, Any]] = []

    # SQLite CURRENT_TIMESTAMP stores naive UTC timestamps
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for app in apps:
        app_id = app["id"]
        applied_dt = _parse_ts(app.get("applied_at"))
        if not applied_dt:
            continue

        portal = app.get("portal") or "Unknown"
        status = app.get("status")
        timeline = timelines_by_app.get(app_id, [])

        first_resp_dt = None
        first_interview_dt = None
        first_offer_dt = None
        first_rejection_dt = None

        for stage in timeline:
            st_name = (stage.get("stage") or "").lower()
            ts = _parse_ts(stage.get("timestamp"))
            if not ts or st_name == "applied":
                continue
            if first_resp_dt is None or ts < first_resp_dt:
                first_resp_dt = ts
            if st_name in ("interview", "technical") and (first_interview_dt is None or ts < first_interview_dt):
                first_interview_dt = ts
            if st_name in ("offer", "accepted") and (first_offer_dt is None or ts < first_offer_dt):
                first_offer_dt = ts
            if st_name == "rejected" and (first_rejection_dt is None or ts < first_rejection_dt):
                first_rejection_dt = ts

        if not first_resp_dt and status != "applied":
            first_resp_dt = _parse_ts(app.get("updated_at"))

        if first_resp_dt and first_resp_dt >= applied_dt:
            diff_days = round((first_resp_dt - applied_dt).total_seconds() / 86400.0, 1)
            response_durations.append(diff_days)
            portal_durations[portal].append(diff_days)
        elif status == "applied":
            days_waiting = round((now - applied_dt).total_seconds() / 86400.0, 1)
            if days_waiting >= 14:
                stagnant_apps.append({
                    "id": app_id,
                    "company": app.get("company"),
                    "role": app.get("role"),
                    "portal": portal,
                    "days_waiting": days_waiting,
                })

        if first_interview_dt and first_interview_dt >= applied_dt:
            interview_durations.append(round((first_interview_dt - applied_dt).total_seconds() / 86400.0, 1))
        elif status in ("interview", "technical") and first_resp_dt and first_resp_dt >= applied_dt:
            interview_durations.append(round((first_resp_dt - applied_dt).total_seconds() / 86400.0, 1))

        if first_offer_dt and first_offer_dt >= applied_dt:
            offer_durations.append(round((first_offer_dt - applied_dt).total_seconds() / 86400.0, 1))
        elif status in ("offer", "accepted") and first_resp_dt and first_resp_dt >= applied_dt:
            offer_durations.append(round((first_resp_dt - applied_dt).total_seconds() / 86400.0, 1))

        if first_rejection_dt and first_rejection_dt >= applied_dt:
            rejection_durations.append(round((first_rejection_dt - applied_dt).total_seconds() / 86400.0, 1))
        elif status == "rejected" and first_resp_dt and first_resp_dt >= applied_dt:
            rejection_durations.append(round((first_resp_dt - applied_dt).total_seconds() / 86400.0, 1))

    avg_resp = round(sum(response_durations) / max(len(response_durations), 1), 1) if response_durations else 0.0
    sorted_durs = sorted(response_durations)
    median_resp = sorted_durs[len(sorted_durs) // 2] if sorted_durs else 0.0

    avg_interview = round(sum(interview_durations) / max(len(interview_durations), 1), 1) if interview_durations else 0.0
    avg_offer = round(sum(offer_durations) / max(len(offer_durations), 1), 1) if offer_durations else 0.0
    avg_rejection = round(sum(rejection_durations) / max(len(rejection_durations), 1), 1) if rejection_durations else 0.0

    portal_avg = {
        p: round(sum(durs) / max(len(durs), 1), 1)
        for p, durs in portal_durations.items()
    }

    return {
        "average_response_days": avg_resp,
        "median_response_days": median_resp,
        "average_time_to_interview_days": avg_interview,
        "average_time_to_offer_days": avg_offer,
        "average_time_to_rejection_days": avg_rejection,
        "portal_response_times": portal_avg,
        "stagnant_applications_count": len(stagnant_apps),
        "stagnant_applications": stagnant_apps[:10],
    }


def get_full_analytics_dashboard() -> dict[str, Any]:
    """Compile comprehensive analytics dashboard combining funnel, velocity, and response times."""
    stats = get_application_stats()
    velocity = get_weekly_application_velocity(weeks=8)
    response_times = get_response_time_metrics()

    return {
        "overview": {
            "total_applications": stats["total_applications"],
            "active_applications": stats["active_applications"],
            "interview_rate": stats["interview_rate"],
            "offer_rate": stats["offer_rate"],
        },
        "funnel": stats["funnel_conversion"],
        "velocity": velocity,
        "response_metrics": response_times,
        "top_companies": stats["top_companies"],
        "top_portals": stats["top_performing_portals"],
    }
