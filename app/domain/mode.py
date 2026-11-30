"""Consultation state machine and per-utterance mode logic (pure)."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.wake import find_wake_phrases

STATES = ["created", "intake", "conversation", "prescription", "review", "approved", "printed", "cancelled"]
LIVE_STATES = {"created", "intake", "conversation", "prescription"}

ALLOWED = {
    "created": {"intake", "cancelled"},
    "intake": {"conversation", "prescription", "cancelled"},
    "conversation": {"prescription", "cancelled"},
    "prescription": {"review", "cancelled"},
    "review": {"approved", "cancelled"},
    "approved": {"printed", "review", "cancelled"},
    "printed": {"review", "printed", "cancelled"},
    "cancelled": set(),
}


class InvalidTransition(Exception):
    def __init__(self, current: str, target: str, why: str = ""):
        msg = f"Cannot move consultation from '{current}' to '{target}'."
        if why:
            msg += f" {why}"
        super().__init__(msg)
        self.current = current
        self.target = target


def check_transition(current: str, target: str) -> None:
    if target not in ALLOWED.get(current, set()):
        raise InvalidTransition(current, target)


@dataclass
class StepResult:
    state: str
    mode_at_start: str
    dictation_text: str | None
    events: list[dict] = field(default_factory=list)


def step(state: str, speaker: str, text: str, threshold: int = 80) -> StepResult:
    """Apply one utterance to the consultation state. Only doctor utterances can trigger wake phrases."""
    if state == "created":
        state = "intake"
    start_mode = state
    events: list[dict] = []
    if state not in LIVE_STATES:
        return StepResult(state, start_mode, None, events)

    if speaker == "patient" and state == "intake":
        state = "conversation"
        events.append({"type": "mode_changed", "mode": state})

    if speaker != "doctor":
        return StepResult(state, start_mode, None, events)

    dictation: list[str] = []
    cursor = 0
    for wm in find_wake_phrases(text, threshold):
        if wm.kind == "start" and state in ("intake", "conversation"):
            state = "prescription"
            cursor = wm.end
            events.append({"type": "mode_changed", "mode": state})
        elif wm.kind == "done" and state == "prescription":
            dictation.append(text[cursor: wm.start])
            cursor = len(text)
            state = "review"
            events.append({"type": "mode_changed", "mode": state})
            break
    if state == "prescription":
        dictation.append(text[cursor:])
    joined = " ".join(p.strip(" ,") for p in dictation if p.strip(" ,."))
    return StepResult(state, start_mode, joined or None, events)


@dataclass
class ReplayUtterance:
    id: str
    speaker: str
    text: str


def replay(initial_state: str, utterances: list[ReplayUtterance], threshold: int = 80) -> tuple[str, dict[str, StepResult]]:
    """Re-run mode logic over all utterances in order (after a speaker-label correction)."""
    state = "intake" if initial_state == "created" else initial_state
    results: dict[str, StepResult] = {}
    for u in utterances:
        res = step(state, u.speaker, u.text or "", threshold)
        results[u.id] = res
        state = res.state
    return state, results
