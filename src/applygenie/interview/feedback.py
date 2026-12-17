"""Interview scoring rubrics and feedback generation.

Implements structured 1-5 evaluations across Coding, Behavioral, and System Design.
"""

from typing import Any


def _validate_scores(score_map: dict[str, int]) -> dict[str, int]:
    """Validate that all rubric scores are integers between 1 and 5 inclusive."""
    for name, val in score_map.items():
        if not isinstance(val, int) or isinstance(val, bool) or val < 1 or val > 5:
            raise ValueError(f"Invalid score for '{name}': {val}. Scores must be integers between 1 and 5.")
    return score_map


def format_coding_rubric(
    correctness: int,
    complexity: int,
    code_quality: int,
    communication: int,
    feedback_notes: str,
) -> dict[str, Any]:
    """Generate standardized coding evaluation report card."""
    scores = _validate_scores({
        "algorithmic_correctness": correctness,
        "time_space_complexity": complexity,
        "code_quality_and_style": code_quality,
        "technical_communication": communication,
    })
    overall_score = round(sum(scores.values()) / len(scores), 1)

    return {
        "interview_type": "coding",
        "scores": scores,
        "overall_score": f"{overall_score}/5.0",
        "verdict": "STRONG HIRE" if overall_score >= 4.5 else ("HIRE" if overall_score >= 3.8 else ("LEAN HIRE" if overall_score >= 3.0 else "NO HIRE")),
        "coaching_feedback": feedback_notes,
    }


def format_behavioral_rubric(
    star_structure: int,
    ownership: int,
    measurable_impact: int,
    cultural_alignment: int,
    delivery: int,
    feedback_notes: str,
) -> dict[str, Any]:
    """Generate standardized behavioral evaluation report card."""
    scores = _validate_scores({
        "star_structure": star_structure,
        "personal_ownership": ownership,
        "measurable_impact": measurable_impact,
        "company_cultural_alignment": cultural_alignment,
        "executive_presence_and_delivery": delivery,
    })
    overall_score = round(sum(scores.values()) / len(scores), 1)

    return {
        "interview_type": "behavioral",
        "scores": scores,
        "overall_score": f"{overall_score}/5.0",
        "verdict": "STRONG HIRE" if overall_score >= 4.5 else ("HIRE" if overall_score >= 3.8 else ("LEAN HIRE" if overall_score >= 3.0 else "NO HIRE")),
        "coaching_feedback": feedback_notes,
    }


def format_system_design_rubric(
    requirements_clarity: int,
    component_architecture: int,
    data_modeling: int,
    tradeoffs: int,
    fault_tolerance: int,
    feedback_notes: str,
) -> dict[str, Any]:
    """Generate standardized system design evaluation report card."""
    scores = _validate_scores({
        "requirements_and_scope": requirements_clarity,
        "component_architecture": component_architecture,
        "data_modeling_and_storage": data_modeling,
        "tradeoff_justification": tradeoffs,
        "fault_tolerance_and_resilience": fault_tolerance,
    })
    overall_score = round(sum(scores.values()) / len(scores), 1)

    return {
        "interview_type": "system_design",
        "scores": scores,
        "overall_score": f"{overall_score}/5.0",
        "verdict": "STAFF / PRINCIPAL" if overall_score >= 4.7 else ("SENIOR" if overall_score >= 4.0 else ("MID-LEVEL" if overall_score >= 3.0 else "NEEDS PREPARATION")),
        "coaching_feedback": feedback_notes,
    }
