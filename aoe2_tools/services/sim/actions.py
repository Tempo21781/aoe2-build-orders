# aoe2_tools/services/sim/actions.py

from dataclasses import dataclass
from typing import Optional, Dict, Any, List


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
    action_id: Optional[str] = None  # ID for cross-unit triggers
    step_id: Optional[str] = None  # ID of step this action came from


def parse_actions(raw_actions, current_time=0):
    """
    Parse actions from frontend payload.
    If actions don't have start/end times, calculate them based on order.
    """
    from aoe2_tools.services.sim.constants import (
        BUILDINGS, UNITS, TECHS, LURE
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
                end = start + LURE["Deer"]["work"]
            elif kind == "lure_boar":
                end = start + LURE["Boar"]["work"]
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
            # Infinite action - don't update last_end
            # The next action should not be scheduled until this one ends
            # (which happens when resource depletes or manually ended)
            # Keep last_end at current value so next action won't start
            # concurrently. add_action method will handle preventing overlaps.
            pass

    # Sort by start time to ensure correct order
    actions.sort(key=lambda a: a.start)
    return actions


def parse_steps(
    raw_steps: List[Dict[str, Any]], unit_id: str, state
) -> List[Dict[str, Any]]:
    """
    Parse steps from frontend payload.
    Steps have triggers and contain actions with priorities.
    Returns a list of parsed steps ready for execution.
    """
    parsed_steps = []

    for step in raw_steps:
        step_id = step.get("id")
        trigger = step.get("trigger")
        actions = step.get("actions", [])

        # Parse actions in the step
        parsed_actions = []
        for action_raw in actions:
            action_id = action_raw.get("id")
            kind = action_raw.get("action_type")
            priority = action_raw.get("priority", 0)
            params = action_raw.get("params", {})
            target = action_raw.get("target") or params.get("target")

            if kind not in ACTION_KINDS:
                raise ValueError(f"Invalid action kind: {kind}")

            parsed_actions.append({
                "id": action_id,
                "kind": kind,
                "priority": priority,
                "params": params,
                "target": target,
            })

        # Sort by priority (lower number = higher priority)
        parsed_actions.sort(key=lambda a: a["priority"])

        parsed_steps.append({
            "id": step_id,
            "trigger": trigger,
            "actions": parsed_actions,
            # Track which action IDs have been executed
            "executed_actions": set(),
        })

    return parsed_steps


def select_action_from_step(
    step: Dict[str, Any], state, pending_costs: Dict[str, float] = None
) -> Optional[Dict[str, Any]]:
    """
    Select the first available action from a step based on priority.
    Checks resource availability, building existence, etc.
    Returns the selected action or None if none are available.

    Args:
        step: Step dictionary with actions
        state: GameState to check resources against
        pending_costs: Optional dict to track pending resource costs
                       (keys: "food", "wood", "gold", "stone")
    """
    from aoe2_tools.services.sim.constants import (
        BUILDINGS, UNITS, TECHS
    )
    from aoe2_tools.services.sim.engine import _can_afford, _apply_cost

    if pending_costs is None:
        pending_costs = {"food": 0, "wood": 0, "gold": 0, "stone": 0}

    # Get executed actions set from step (initialize if not exists)
    executed_actions = step.get("executed_actions", set())
    if "executed_actions" not in step:
        step["executed_actions"] = executed_actions

    for action in step["actions"]:
        action_id = action.get("id")
        kind = action["kind"]
        params = action["params"]

        # For produce actions, don't check executed_actions - allow queuing
        # For other actions, skip if already executed
        if kind != "produce":
            if action_id and action_id in executed_actions:
                continue

        if kind == "build":
            building_type = params.get("building_type")
            target = action.get("target")

            # Check if target building already exists (is already built)
            # If it exists in state.units, the building is already there
            # We should still allow the action to be selected so it appears
            # in the timeline, but mark it so _apply_build knows to skip
            # the actual building work
            if target and target in state.units:
                # Building already exists - mark action to skip work
                # but still return it so it appears in timeline
                params["_building_already_exists"] = True
                # Still need to check if we can afford it (for consistency)
                # but we won't actually deduct resources if already exists

            # Check if we can afford it (accounting for pending costs)
            # Skip resource check if building already exists
            if not params.get("_building_already_exists"):
                if building_type and building_type in BUILDINGS:
                    cost = BUILDINGS[building_type].get("cost", {})
                    # Check against available resources minus pending costs
                    available = {
                        "food": state.food - pending_costs["food"],
                        "wood": state.wood - pending_costs["wood"],
                        "gold": state.gold - pending_costs["gold"],
                        "stone": state.stone - pending_costs["stone"],
                    }
                    # Create a temporary state-like object
                    # for affordability check

                    class TempState:
                        def __init__(self, available):
                            self.food = available["food"]
                            self.wood = available["wood"]
                            self.gold = available["gold"]
                            self.stone = available["stone"]

                    temp_state = TempState(available)
                    if not _can_afford(temp_state, cost):
                        continue

                    # Deduct resources immediately and track in pending_costs
                    _apply_cost(state, cost)
                    pending_costs["food"] += cost.get("food", 0)
                    pending_costs["wood"] += cost.get("wood", 0)
                    pending_costs["gold"] += cost.get("gold", 0)
                    pending_costs["stone"] += cost.get("stone", 0)
                    # Mark that cost was already paid
                    params["_cost_paid"] = True

            # Action is available (even if building already exists)
            return action

        elif kind == "gather":
            resource = params.get("resource")
            target = action.get("target")

            # Check if resource node exists and has resources
            if target and target in state.resources:
                node = state.resources[target]
                if node.remaining > 0:
                    return action
            elif resource:
                # Find first available node of this resource type
                for node_id, node in state.resources.items():
                    if (node.type == resource and
                            node.remaining > 0 and
                            node.discovered):
                        action["target"] = node_id
                        return action

            # No available resource, try next action
            continue

        elif kind == "produce":
            # For produce actions, check if we can afford it
            # But don't check if already executing - allow queuing
            unit_type = params.get("unit_type")
            if unit_type and unit_type in UNITS:
                cost = UNITS[unit_type].get("cost", {})
                # Check against available resources minus pending costs
                available = {
                    "food": state.food - pending_costs["food"],
                    "wood": state.wood - pending_costs["wood"],
                    "gold": state.gold - pending_costs["gold"],
                    "stone": state.stone - pending_costs["stone"],
                }

                class TempState:
                    def __init__(self, available):
                        self.food = available["food"]
                        self.wood = available["wood"]
                        self.gold = available["gold"]
                        self.stone = available["stone"]

                temp_state = TempState(available)
                if not _can_afford(temp_state, cost):
                    continue

                # Deduct resources immediately and track in pending_costs
                _apply_cost(state, cost)
                pending_costs["food"] += cost.get("food", 0)
                pending_costs["wood"] += cost.get("wood", 0)
                pending_costs["gold"] += cost.get("gold", 0)
                pending_costs["stone"] += cost.get("stone", 0)
                # Mark that cost was already paid
                params["_cost_paid"] = True

            # Produce action is available (can be queued multiple times)
            return action

        elif kind == "research":
            # For research actions, check if we can afford it
            tech = params.get("tech")
            if tech and tech in TECHS:
                cost = TECHS[tech].get("cost", {})
                # Check against available resources minus pending costs
                available = {
                    "food": state.food - pending_costs["food"],
                    "wood": state.wood - pending_costs["wood"],
                    "gold": state.gold - pending_costs["gold"],
                    "stone": state.stone - pending_costs["stone"],
                }

                class TempState:
                    def __init__(self, available):
                        self.food = available["food"]
                        self.wood = available["wood"]
                        self.gold = available["gold"]
                        self.stone = available["stone"]

                temp_state = TempState(available)
                if not _can_afford(temp_state, cost):
                    continue

                # Deduct resources immediately and track in pending_costs
                _apply_cost(state, cost)
                pending_costs["food"] += cost.get("food", 0)
                pending_costs["wood"] += cost.get("wood", 0)
                pending_costs["gold"] += cost.get("gold", 0)
                pending_costs["stone"] += cost.get("stone", 0)
                # Mark that cost was already paid
                params["_cost_paid"] = True

            # Research action is available
            return action

        else:
            # For other action types (idle, walk, scout, lure),
            # assume available
            return action

    return None


def _can_afford(state, cost: Dict[str, float]) -> bool:
    """Check if state has enough resources for cost."""
    if cost.get("food", 0) > state.food:
        return False
    if cost.get("wood", 0) > state.wood:
        return False
    if cost.get("gold", 0) > state.gold:
        return False
    if cost.get("stone", 0) > state.stone:
        return False
    return True
