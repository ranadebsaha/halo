"""Server-owned versioned onboarding state machine (Tasks 14-15).

The browser never decides whether onboarding is complete: it only reads the
persisted state through the authenticated API and routes on it. The ordered
step list and version live here so the API schema, the state machine, and the
tests all derive from one place.
"""

from __future__ import annotations

ONBOARDING_VERSION = 2
ONBOARDING_STEPS: tuple[str, ...] = ("resume", "details", "experience", "skills", "goal", "review")
ONBOARDING_STATUSES: tuple[str, ...] = ("in_progress", "completed")


class OnboardingTransitionError(ValueError):
    """Raised when a requested step jump is not a valid transition."""


def initial_fields() -> dict:
    """The state a user starts with at the current onboarding version."""
    return {
        "version": ONBOARDING_VERSION,
        "step": ONBOARDING_STEPS[0],
        "status": "in_progress",
        "completed_at": None,
    }


def normalize_state(row: dict) -> dict:
    """Map a persisted row (or a fresh default) to the public state shape."""
    if row["version"] != ONBOARDING_VERSION:
        # A row from an older onboarding version is not evidence of completion
        # for the current version: restart at the first step.
        fields = initial_fields()
    else:
        fields = {
            "version": row["version"],
            "step": row["step"],
            "status": row["status"],
            "completed_at": row["completed_at"],
        }
    return {
        "version": fields["version"],
        "step": fields["step"],
        "status": fields["status"],
        "completed_at": fields["completed_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def advance(state: dict, completed_step: str, now: str) -> dict:
    """Apply a step-completion request to a normalized state.

    The request must name the current step; completing the last step marks the
    onboarding version completed. Anything else is an invalid jump and raises.
    """
    if completed_step not in ONBOARDING_STEPS:
        raise OnboardingTransitionError(f"Unknown onboarding step: {completed_step!r}.")
    if state["version"] != ONBOARDING_VERSION:
        raise OnboardingTransitionError("Onboarding state belongs to an older version; restart setup.")
    if state["status"] == "completed":
        raise OnboardingTransitionError("Onboarding is already completed for this version.")
    if completed_step != state["step"]:
        raise OnboardingTransitionError(
            f"Out-of-order step: current step is {state['step']!r}, not {completed_step!r}."
        )
    index = ONBOARDING_STEPS.index(state["step"])
    last = index == len(ONBOARDING_STEPS) - 1
    return {
        "version": state["version"],
        "step": state["step"] if last else ONBOARDING_STEPS[index + 1],
        "status": "completed" if last else "in_progress",
        "completed_at": now if last else None,
    }


def regress(state: dict, target_step: str) -> dict:
    """Move back to an earlier step. Only valid while in progress and only to
    a step strictly before the current one; anything else is an invalid jump."""
    if target_step not in ONBOARDING_STEPS:
        raise OnboardingTransitionError(f"Unknown onboarding step: {target_step!r}.")
    if state["version"] != ONBOARDING_VERSION:
        raise OnboardingTransitionError("Onboarding state belongs to an older version; restart setup.")
    if state["status"] == "completed":
        raise OnboardingTransitionError("Onboarding is already completed for this version.")
    current = ONBOARDING_STEPS.index(state["step"])
    target = ONBOARDING_STEPS.index(target_step)
    if target >= current:
        raise OnboardingTransitionError(
            f"Cannot move back to {target_step!r}: current step is {state['step']!r}."
        )
    return {
        "version": state["version"],
        "step": target_step,
        "status": "in_progress",
        "completed_at": None,
    }


def advance_to_completed(state: dict, now: str) -> dict:
    """Complete every remaining step in order (used by the final profile
    submit, which is the one action that may finish the whole version)."""
    current = dict(state)
    while current["status"] != "completed":
        current = advance(current, current["step"], now)
    return current
