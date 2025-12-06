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
    "blank",
}


@dataclass
class Action:
    kind: str
    start: int
    end: Optional[int] = None
    target: Optional[str] = None
    data: Dict[str, Any] = None


def parse_actions(raw_actions, current_time=0):
    """
    Parse actions from frontend payload.
    If actions don't have start/end times, calculate them based on order.
    """
    from aoe2_tools.services.sim.constants import (
        BUILDINGS, UNITS, TECHS, LURE_DURATION
    )

    actions = []
    last_end = current_time

    for raw in raw_actions:
        kind = raw.get("action_type")
        if kind not in ACTION_KINDS:
            raise ValueError(f"Invalid action kind: {kind}")

        # Get start/end from payload if provided, otherwise calculate
        start = raw.get("start")
        end = raw.get("end")

        if start is None:
            # No start time provided - calculate based on previous action
            start = last_end
        else:
            start = int(start)

        # Calculate end time if not provided
        if end is None:
            data = raw.get("params", {}) or {}
            if kind == "build":
                building_type = data.get("building_type")
                if building_type and building_type in BUILDINGS:
                    duration = BUILDINGS[building_type]["work"]
                    end = start + duration
            elif kind == "produce":
                unit_type = data.get("unit_type")
                if unit_type and unit_type in UNITS:
                    duration = UNITS[unit_type]["time"]
                    end = start + duration
            elif kind == "research":
                tech = data.get("tech")
                if tech and tech in TECHS:
                    duration = TECHS[tech]["time"]
                    end = start + duration
            elif kind == "lure_deer":
                end = start + LURE_DURATION["Deer"]
            elif kind == "lure_boar":
                end = start + LURE_DURATION["Boar"]
            # gather, idle, walk, scout actions are infinite (end=None)
        else:
            end = int(end)

        target = raw.get("target")
        data = raw.get("params", {}) or {}

        action = Action(
            kind=kind,
            start=start,
            end=end,
            target=target,
            data=data,
        )
        actions.append(action)

        # Update last_end for next action
        if end is not None:
            last_end = end
        else:
            # Infinite action - use start as marker
            # Backend will handle preventing concurrent actions
            last_end = start

    # Sort by start time to ensure correct order
    actions.sort(key=lambda a: a.start)
    return actions
