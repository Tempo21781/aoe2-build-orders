# aoe2_tools/services/sim/actions.py

from dataclasses import dataclass
from typing import Optional, Dict, Any


ACTION_KINDS = {
    "idle",
    "walk",
    "gather",
    "build",
    "produce",
    "research",
    "scout",
    "lure_deer",
    "lure_boar",
}


@dataclass
class Action:
    kind: str
    start: int
    end: Optional[int] = None
    target: Optional[str] = None
    data: Dict[str, Any] = None


def parse_actions(raw_actions):
    actions = []
    for raw in raw_actions:
        kind = raw.get("action_type")
        if kind not in ACTION_KINDS:
            raise ValueError(f"Invalid action kind: {kind}")

        start = int(raw.get("start", 0))
        end = raw.get("end")
        if end is not None:
            end = int(end)

        target = raw.get("target")
        data = raw.get("params", {}) or {}

        actions.append(
            Action(
                kind=kind,
                start=start,
                end=end,
                target=target,
                data=data,
            )
        )

    actions.sort(key=lambda a: a.start)
    return actions
