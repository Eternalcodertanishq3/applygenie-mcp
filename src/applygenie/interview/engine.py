"""Interview session engine orchestrator.

Creates, routes, and tracks mock interview practice sessions.
"""

import uuid
from typing import Any
from applygenie.interview.question_bank import (
    CODING_QUESTIONS,
    BEHAVIORAL_QUESTIONS,
    SYSTEM_DESIGN_QUESTIONS,
)
from applygenie.interview.coding import CodingSimulator
from applygenie.interview.behavioral import BehavioralCoach
from applygenie.interview.system_design import SystemDesignInterviewer


class InterviewSessionEngine:
    """Manages active candidate interview sessions with multi-session support."""

    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, Any]] = {}
        self.active_session_id: str | None = None
        self.active_session: dict[str, Any] | None = None

    def _get_session(self, session_id: str | None = None) -> dict[str, Any] | None:
        if session_id and session_id in self.sessions:
            return self.sessions[session_id]
        if session_id and session_id not in self.sessions:
            return None
        return self.active_session

    def start_session(
        self,
        session_type: str,
        company: str = "General",
        difficulty: str = "medium",
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """Start a new interview session tailored by company and difficulty."""
        stype = session_type.lower().strip()
        comp_low = company.lower().strip()
        diff_low = difficulty.lower().strip()
        sid = session_id or f"{stype}-{uuid.uuid4().hex[:8]}"

        if stype == "coding":
            exact = [
                q for q in CODING_QUESTIONS
                if q.difficulty.lower() == diff_low
                and comp_low in [c.lower() for c in q.company_tags]
            ]
            by_diff = [q for q in CODING_QUESTIONS if q.difficulty.lower() == diff_low]
            by_comp = [q for q in CODING_QUESTIONS if comp_low in [c.lower() for c in q.company_tags]]
            chosen = (exact or by_diff or by_comp or CODING_QUESTIONS)[0]
            simulator = CodingSimulator(chosen)
            sess = {
                "session_id": sid,
                "type": "coding",
                "instance": simulator,
                "company": company,
                "difficulty": chosen.difficulty,
                "prompt": simulator.get_prompt(),
            }
            self.sessions[sid] = sess
            self.active_session_id = sid
            self.active_session = sess
            return {
                "status": "started",
                "session_id": sid,
                "session_type": "coding",
                "title": chosen.title,
                "difficulty": chosen.difficulty,
                "company": company,
                "prompt": sess["prompt"],
            }

        elif stype == "behavioral":
            comp_matches = [
                q for q in BEHAVIORAL_QUESTIONS
                if comp_low != "general" and comp_low in q.company_framework.lower()
            ]
            if not comp_matches:
                # Difficulty heuristic: easy -> ambiguity/ownership, medium -> conflict/bias, hard -> ownership/failure
                diff_pref = {
                    "easy": ["ambiguity", "bias_for_action"],
                    "medium": ["conflict", "bias_for_action"],
                    "hard": ["ownership", "conflict"],
                }.get(diff_low, [])
                comp_matches = [q for q in BEHAVIORAL_QUESTIONS if q.competency in diff_pref]
            chosen = (comp_matches or BEHAVIORAL_QUESTIONS)[0]
            coach = BehavioralCoach(chosen)
            sess = {
                "session_id": sid,
                "type": "behavioral",
                "instance": coach,
                "company": company,
                "difficulty": diff_low,
                "prompt": coach.get_prompt(),
            }
            self.sessions[sid] = sess
            self.active_session_id = sid
            self.active_session = sess
            return {
                "status": "started",
                "session_id": sid,
                "session_type": "behavioral",
                "company": company,
                "framework": chosen.company_framework,
                "question": chosen.question,
                "prompt": sess["prompt"],
            }

        elif stype in ("system_design", "system-design"):
            by_diff = [q for q in SYSTEM_DESIGN_QUESTIONS if q.difficulty.lower() == diff_low]
            chosen = (by_diff or SYSTEM_DESIGN_QUESTIONS)[0]
            interviewer = SystemDesignInterviewer(chosen)
            sess = {
                "session_id": sid,
                "type": "system_design",
                "instance": interviewer,
                "company": company,
                "difficulty": chosen.difficulty,
                "prompt": interviewer.get_initial_brief(),
            }
            self.sessions[sid] = sess
            self.active_session_id = sid
            self.active_session = sess
            return {
                "status": "started",
                "session_id": sid,
                "session_type": "system_design",
                "title": chosen.title,
                "difficulty": chosen.difficulty,
                "company": company,
                "prompt": sess["prompt"],
            }
        else:
            return {"error": f"Unknown interview session type: {session_type}. Choose 'coding', 'behavioral', or 'system_design'."}

    def get_hint(self, session_id: str | None = None) -> dict[str, Any]:
        """Request progressive hint for active coding session."""
        sess = self._get_session(session_id)
        if not sess or sess.get("type") != "coding":
            return {"error": "No active coding session to provide hints for."}
        simulator: CodingSimulator = sess["instance"]
        return simulator.get_next_hint()

    def advance_system_design(self, candidate_input: str, session_id: str | None = None) -> dict[str, Any]:
        """Advance system design interview to next phase."""
        sess = self._get_session(session_id)
        if not sess or sess.get("type") != "system_design":
            return {"error": "No active system design session to advance."}
        interviewer: SystemDesignInterviewer = sess["instance"]
        return interviewer.advance_phase(candidate_input)

    def analyze_behavioral_answer(self, answer_text: str, session_id: str | None = None) -> dict[str, Any]:
        """Analyze STAR structure of candidate behavioral response."""
        sess = self._get_session(session_id)
        if session_id is not None:
            if not sess or sess.get("type") != "behavioral":
                return {"error": "No active behavioral session to analyze."}
            coach: BehavioralCoach = sess["instance"]
            return coach.analyze_star_response(answer_text)

        if sess and sess.get("type") == "behavioral":
            coach = sess["instance"]
            return coach.analyze_star_response(answer_text)

        # Stateless fallback when no behavioral session is active
        default_q = BEHAVIORAL_QUESTIONS[0] if BEHAVIORAL_QUESTIONS else None
        coach = BehavioralCoach(default_q)
        result = coach.analyze_star_response(answer_text)
        result["session_mode"] = "stateless"
        return result


session_engine = InterviewSessionEngine()
