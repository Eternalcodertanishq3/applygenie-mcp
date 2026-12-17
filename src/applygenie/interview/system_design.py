"""System design interview 4-phase state machine simulator.

Orchestrates structured architecture interviews across Scope, HLD, Deep Dive, and Stress Test.
"""

from typing import Any
from applygenie.interview.question_bank import SystemDesignQuestion

PHASES = ["1. Scope & Requirements", "2. High-Level Design (HLD)", "3. Component Deep Dive", "4. Stress Scenarios & Bottlenecks"]


class SystemDesignInterviewer:
    """Manages an interactive multi-phase system design interview."""

    def __init__(self, question: SystemDesignQuestion) -> None:
        self.question = question
        self.current_phase_index = 0
        self.proposals: list[dict[str, str]] = []

    @property
    def current_phase(self) -> str:
        if self.current_phase_index < len(PHASES):
            return PHASES[self.current_phase_index]
        return "Debrief & Conclusion"

    def get_initial_brief(self) -> str:
        """Provide initial problem statement and Phase 1 prompt."""
        return (
            f"=== System Design Interview: {self.question.title} ===\n"
            f"Target Scale: {self.question.scale_requirements}\n\n"
            f"Current Phase: {self.current_phase}\n"
            f"Prompt: Before drawing diagrams or selecting databases, clarify functional requirements, "
            f"non-functional requirements (SLAs, latency, consistency), and calculate estimated QPS/Storage."
        )

    def advance_phase(self, candidate_input: str) -> dict[str, Any]:
        """Process candidate input for current phase and move to next checkpoint."""
        phase_completed = self.current_phase
        self.proposals.append({
            "phase": phase_completed,
            "proposal": candidate_input,
        })
        self.current_phase_index = min(self.current_phase_index + 1, len(PHASES))

        match self.current_phase_index:
            case 1:
                next_prompt = (
                    "Phase 2: High-Level Architecture\n"
                    "Define your core client, API Gateway, primary microservices, and high-level data stores. "
                    "List the main API endpoints (e.g. POST /v1/url, GET /:hash)."
                )
            case 2:
                components = ", ".join(self.question.key_components)
                tradeoffs = "; ".join(self.question.tradeoffs_to_probe)
                next_prompt = (
                    f"Phase 3: Component Deep Dive\n"
                    f"Let's focus on key components: {components}.\n"
                    f"What database schema and indexing strategy would you choose? Explain tradeoffs: "
                    f"{tradeoffs}"
                )
            case 3:
                scenarios = "; ".join(self.question.stress_scenarios)
                next_prompt = (
                    f"Phase 4: Stress Testing & Failure Modes\n"
                    f"Scenarios: {scenarios}\n"
                    "Where does the architecture buckle first, and what mitigation (caching, queue backpressure, sharding) do you deploy?"
                )
            case _:
                next_prompt = "Interview phases complete. Ready for holistic architectural debrief."

        word_count = len(candidate_input.split())
        ack = f"Received proposal for {phase_completed} ({word_count} words recorded)."

        return {
            "phase_completed": phase_completed,
            "next_phase": self.current_phase,
            "acknowledgment": ack,
            "candidate_proposal": candidate_input,
            "interviewer_prompt": next_prompt,
            "is_final_phase": self.current_phase_index >= len(PHASES),
        }
