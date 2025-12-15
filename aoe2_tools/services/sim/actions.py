# aoe2_tools/services/sim/actions.py

from dataclasses import dataclass
from typing import Optional, Dict, Any, List


ACTION_KINDS = {
    "idle",
    "walk",
    "walking",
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
            # Make a copy of params to avoid modifying the original payload
            params = dict(action_raw.get("params", {}))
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


def _check_building_prerequisites(
    building_type: str, state, current_time: int
) -> bool:
    """Check if building prerequisites are met.
    
    A building is considered "fully built" if:
    - It exists in state.units
    - It doesn't have an active "build" action (no build action that hasn't ended)
    
    Args:
        building_type: Type of building to check prerequisites for
        state: GameState to check against
        current_time: Current simulation time
        
    Returns:
        True if prerequisites are met, False otherwise
    """
    from aoe2_tools.services.sim.constants import BUILDINGS
    
    building_data = BUILDINGS.get(building_type)
    if not building_data:
        return False
    
    prerequisite = building_data.get("prerequisite", {})
    if not prerequisite:
        return True
    
    buildings_req = prerequisite.get("buildings")
    # Skip techs check for now (not tracking techs yet)
    
    if buildings_req is None:
        return True
    
    # buildings_req format: {"count": 1, "from": ["Barracks"]}
    required_count = buildings_req.get("count", 0)
    required_types = buildings_req.get("from", [])
    
    if required_count == 0 or not required_types:
        return True
    
    # Count fully built buildings of required types
    # A building is "fully built" if:
    # - It exists in state.units
    # - It doesn't have an active "build" action (no build action that hasn't ended)
    built_count = 0
    
    for unit in state.units.values():
        if unit.type not in required_types:
            continue
        
        # Check if building is fully built (not currently being built)
        is_building = False
        for action in unit.actions:
            if action.kind == "build":
                # If build action has no end or hasn't ended yet, it's being built
                if action.end is None or action.end > current_time:
                    is_building = True
                    break
        
        if not is_building:
            built_count += 1
    
    return built_count >= required_count


def select_action_from_step(
    step: Dict[str, Any], state, pending_costs: Dict[str, float] = None,
    unit_id: str = None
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
        unit_id: Optional unit ID to check if unit is currently researching
    """
    from aoe2_tools.services.sim.constants import (
        BUILDINGS, UNITS, TECHS
    )
    from aoe2_tools.services.sim.engine import _can_afford, _apply_cost

    if pending_costs is None:
        pending_costs = {
            "food": 0, "wood": 0, "gold": 0, "stone": 0, "population": 0
        }

    # Get executed actions set from step (initialize if not exists)
    executed_actions = step.get("executed_actions", set())
    if "executed_actions" not in step:
        step["executed_actions"] = executed_actions

    for action in step["actions"]:
        # Note: action.get("id") is the instruction ID from frontend.
        # We no longer check executed_actions by instruction_id because
        # the same instruction can be executed multiple times (e.g., building
        # multiple houses). Each execution gets a unique action_id generated
        # by _execute_action_from_step.
        # Create a copy of the action to avoid modifying the original
        # (important for queued produce actions)
        action = dict(action)
        kind = action["kind"]
        # Copy params to avoid modifying original (important for queued
        # produce actions)
        params = dict(action["params"])
        action["params"] = params

        if kind == "build":
            building_type = params.get("building_type")
            target = action.get("target")

            # Check if target building already exists (is already built)
            # If it exists, skip this action and try the next one
            # This allows continuous building of different buildings
            if target and target in state.units:
                # Building already exists - skip this action
                # Continue to next action in the step
                continue

            # Check if a work node already exists for this target building
            # (multiple villagers can join the same build task)
            # If one exists, we'll join it instead of creating a new one
            existing_work_node = None
            if target and building_type:
                for node_id, node in state.resources.items():
                    if (node.type == "building_work" and
                            node.item == building_type and
                            node.subtype == target):
                        existing_work_node = node
                        break

            # Also check for pending build actions from other units
            # that target the same building (actions created but not yet
            # executed). If found, we'll join that build instead of creating
            # a new one
            pending_build_action = None
            if not existing_work_node and target and building_type:
                for other_unit in state.units.values():
                    if other_unit.id == unit_id:
                        # Skip self
                        continue
                    # Check all actions (including future ones) for matching
                    # build
                    for other_action in other_unit.actions:
                        if (other_action.kind == "build" and
                                other_action.data.get("building_type") ==
                                building_type):
                            other_target = (
                                other_action.data.get("_target_building_id") or
                                other_action.target)
                            if other_target == target:
                                # Found a pending build action for the same
                                # target
                                pending_build_action = other_action
                                break
                    if pending_build_action:
                        break

            # Check prerequisites before checking affordability
            if building_type:
                if not _check_building_prerequisites(
                    building_type, state, state.time
                ):
                    # Prerequisites not met, skip this action
                    continue

            # Check if we can afford it (accounting for pending costs)
            # Only pay cost if we're creating a new build, not joining existing
            if building_type and building_type in BUILDINGS:
                cost = BUILDINGS[building_type].get("cost", {})

                if existing_work_node or pending_build_action:
                    # Joining existing build - don't pay cost
                    # Mark that no cost should be paid
                    params["_cost_paid"] = False
                else:
                    # Creating new build - check affordability and pay cost
                    # Check against available resources minus pending costs
                    available = {
                        "food": state.food - pending_costs["food"],
                        "wood": state.wood - pending_costs["wood"],
                        "gold": state.gold - pending_costs["gold"],
                        "stone": state.stone - pending_costs["stone"],
                        "population": (
                            state.population - pending_costs["population"]
                        ),
                    }
                    # Create a temporary state-like object
                    # for affordability check

                    class TempState:
                        def __init__(self, available):
                            self.food = available["food"]
                            self.wood = available["wood"]
                            self.gold = available["gold"]
                            self.stone = available["stone"]
                            self.population = available.get("population", 0)

                    temp_state = TempState(available)
                    if not _can_afford(temp_state, cost):
                        continue

                    # Deduct resources immediately and track in pending_costs
                    _apply_cost(state, cost)
                    pending_costs["food"] += cost.get("food", 0)
                    pending_costs["wood"] += cost.get("wood", 0)
                    pending_costs["gold"] += cost.get("gold", 0)
                    pending_costs["stone"] += cost.get("stone", 0)
                    pending_costs["population"] += cost.get("population", 0)
                    # Mark that cost was already paid
                    params["_cost_paid"] = True

            # Action is available
            return action

        elif kind == "gather":
            resource = params.get("resource")
            target = action.get("target")

            # Special handling: if target is a hunt/deer node but not
            # discovered, fall back to resource-based search (prioritizes boar)
            if target and target in state.resources:
                node = state.resources[target]
                # If target is a hunt node and not discovered, fall through to
                # resource-based search (which will prioritize boar)
                if node.type == "hunt" and not node.discovered:
                    # Don't use the specific target - use resource-based search
                    # This allows boar priority logic to work
                    target = None
                    # Ensure resource is set to "hunt" if not already
                    if not resource:
                        resource = "hunt"
                else:
                    # For other cases, check the specific target
                    # For sheep, hunt, and boar nodes, must be discovered
                    if (node.type in ("sheep", "hunt", "boar") and
                            not node.discovered):
                        # Node not discovered - skip this action
                        continue
                    if node.remaining > 0:
                        return action
                    else:
                        # If target has no resources, fall through to
                        # resource-based search
                        target = None
                        if not resource:
                            resource = node.type
                            # Map boar/hunt types to "hunt" resource
                            if resource == "boar":
                                resource = "hunt"
                            elif resource == "hunt":
                                resource = "hunt"

            if resource:
                # Special handling for "farm" resource:
                # check for available farm, or build one
                if resource == "farm":
                    # First, check if there's an available farm resource node
                    # (not being built, has remaining > 0, has < 1 worker)
                    # Also check if any unit already has a gather action targeting it
                    available_farm_nodes = []
                    for node_id, node in state.resources.items():
                        if (node.type == "farm" and
                            node.remaining > 0 and
                            len(node.workers) < 1):  # Max 1 worker per farm
                            # Check if any unit already has a gather action targeting this farm
                            already_targeted = False
                            for other_unit in state.units.values():
                                for other_action in other_unit.actions:
                                    if (other_action.kind == "gather" and
                                            other_action.target == node_id and
                                            (other_action.end is None or
                                             other_action.end > state.time)):
                                        already_targeted = True
                                        break
                                if already_targeted:
                                    break
                            if not already_targeted:
                                available_farm_nodes.append((node_id, node))
                    
                    if available_farm_nodes:
                        # Use existing farm node
                        available_farm_nodes.sort(key=lambda x: x[0])
                        node_id, _ = available_farm_nodes[0]
                        action["target"] = node_id
                        return action
                    
                    # No available farm - need to build one
                    # Check if there's already a farm being built
                    farms_being_built = [
                        n for n in state.resources.values()
                        if (n.type == "building_work" and
                            n.item == "Farm" and
                            n.remaining > 0)
                    ]
                    
                    if farms_being_built:
                        # Farm is being built, wait for it
                        # Return None to skip this action for now
                        continue
                    
                    # Need to build a new farm
                    # Convert gather action to build action
                    from aoe2_tools.services.sim.constants import BUILDINGS
                    farm_data = BUILDINGS.get("Farm")
                    if not farm_data:
                        continue
                    
                    # Check prerequisites before building
                    if not _check_building_prerequisites(
                        "Farm", state, state.time
                    ):
                        # Prerequisites not met, skip this action
                        continue
                    
                    # Check affordability and deduct cost (similar to regular build)
                    cost = farm_data.get("cost", {})
                    from aoe2_tools.services.sim.engine import _can_afford, _apply_cost
                    
                    # Check against available resources minus pending costs
                    if pending_costs:
                        available = {
                            "food": state.food - pending_costs.get("food", 0),
                            "wood": state.wood - pending_costs.get("wood", 0),
                            "gold": state.gold - pending_costs.get("gold", 0),
                            "stone": state.stone - pending_costs.get("stone", 0),
                        }
                        # Create a temporary state-like object for affordability check
                        class TempState:
                            def __init__(self, available):
                                self.food = available["food"]
                                self.wood = available["wood"]
                                self.gold = available["gold"]
                                self.stone = available["stone"]
                                self.population = available.get("population", 0)
                        
                        temp_state = TempState(available)
                        if not _can_afford(temp_state, cost):
                            continue
                    else:
                        # Check affordability without pending costs
                        if not _can_afford(state, cost):
                            continue
                    
                    # Deduct resources immediately and track in pending_costs
                    _apply_cost(state, cost)
                    if pending_costs is not None:
                        pending_costs["food"] += cost.get("food", 0)
                        pending_costs["wood"] += cost.get("wood", 0)
                        pending_costs["gold"] += cost.get("gold", 0)
                        pending_costs["stone"] += cost.get("stone", 0)
                    
                    # Generate farm resource node ID
                    farm_count = len([
                        n for n in state.resources.values()
                        if n.type == "farm"
                    ])
                    farm_node_id = f"farm-{farm_count + 1}"
                    
                    # Create build action targeting the farm resource node
                    build_action = dict(action)  # Copy the action
                    build_action["kind"] = "build"
                    build_action["params"] = dict(params)  # Copy params
                    build_action["params"]["building_type"] = "Farm"
                    build_action["params"]["target_resource_node"] = farm_node_id
                    build_action["params"]["_cost_paid"] = True  # Mark cost as paid
                    build_action["target"] = None  # Will be set when work node is created
                    return build_action
                
                # Special handling for "hunt" resource:
                # prioritize boar, then deer
                elif resource == "hunt":
                    # First, try to find an available boar node
                    boar_nodes = [
                        (node_id, node)
                        for node_id, node in state.resources.items()
                        if (node.type == "boar" and
                            node.remaining > 0 and
                            node.discovered)
                    ]
                    if boar_nodes:
                        # Sort by ID for consistent ordering, take first
                        boar_nodes.sort(key=lambda x: x[0])
                        node_id, _ = boar_nodes[0]
                        action["target"] = node_id
                        return action

                    # No boar available, try deer/hunt nodes
                    # Note: deer nodes must be discovered (lured) first
                    hunt_nodes = [
                        (node_id, node)
                        for node_id, node in state.resources.items()
                        if (node.type == "hunt" and
                            node.remaining > 0 and
                            node.discovered)
                    ]
                    if hunt_nodes:
                        # Sort by ID for consistent ordering, take first
                        hunt_nodes.sort(key=lambda x: x[0])
                        node_id, _ = hunt_nodes[0]
                        action["target"] = node_id
                        return action
                else:
                    # For other resources, find first available node
                    for node_id, node in state.resources.items():
                        if (node.type == resource and
                                node.remaining > 0 and
                                node.discovered):
                            action["target"] = node_id
                            return action

            # No available resource, try next action
            continue

        elif kind == "produce":
            # If unit is currently researching, skip produce actions
            # Research takes priority and blocks production
            is_researching = False
            if unit_id and unit_id in state.units:
                unit = state.units[unit_id]
                current_action = unit.current_action(state.time)
                if current_action and current_action.kind == "research":
                    # Unit is researching - skip produce actions
                    is_researching = True
                else:
                    # Also check if there's a research work node for this unit
                    for node_id, node in state.resources.items():
                        if (node.subtype == "research" and
                                unit_id in node.workers):
                            # Unit is working on research - skip produce
                            is_researching = True
                            break

            if is_researching:
                # Skip produce actions while researching
                continue

            # For produce actions, check if we can afford it
            # But don't check if already executing - allow queuing
            # NOTE: We check affordability here but DON'T deduct cost yet.
            # Cost will be deducted when the action actually starts (in
            # _apply_produce), because the TC can only produce one unit at a
            # time and queued actions haven't started yet.
            unit_type = params.get("unit_type")
            if unit_type and unit_type in UNITS:
                cost = UNITS[unit_type].get("cost", {})
                # Check against available resources minus pending costs
                available = {
                    "food": state.food - pending_costs["food"],
                    "wood": state.wood - pending_costs["wood"],
                    "gold": state.gold - pending_costs["gold"],
                    "stone": state.stone - pending_costs["stone"],
                    "population": (
                        state.population - pending_costs["population"]
                    ),
                }

                class TempState:
                    def __init__(self, available):
                        self.food = available["food"]
                        self.wood = available["wood"]
                        self.gold = available["gold"]
                        self.stone = available["stone"]
                        self.population = available.get("population", 0)

                temp_state = TempState(available)
                if not _can_afford(temp_state, cost):
                    continue

                # Don't deduct cost here - it will be deducted when the action
                # actually starts in _apply_produce. This prevents deducting
                # costs for queued actions that haven't started yet.
                # Mark that cost should be paid when action starts
                params["_cost_paid"] = False

            # Make sure the action dict has the updated params
            # (even if no cost was deducted)
            action["params"] = params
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
                    "population": state.population,
                }

                class TempState:
                    def __init__(self, available):
                        self.food = available["food"]
                        self.wood = available["wood"]
                        self.gold = available["gold"]
                        self.stone = available["stone"]
                        self.population = available.get("population", 0)
                        self.population = available.get("population", 0)

                temp_state = TempState(available)
                if not _can_afford(temp_state, cost):
                    continue

                # Deduct resources immediately and track in pending_costs
                _apply_cost(state, cost)
                pending_costs["food"] += cost.get("food", 0)
                pending_costs["wood"] += cost.get("wood", 0)
                pending_costs["gold"] += cost.get("gold", 0)
                pending_costs["stone"] += cost.get("stone", 0)
                pending_costs["population"] += cost.get("population", 0)
                # Mark that cost was already paid
                params["_cost_paid"] = True

            # Research action is available
            return action

        elif kind == "lure_boar":
            target = action.get("target")
            # If target is provided, check if it exists and is valid
            if target:
                if target in state.resources:
                    node = state.resources[target]
                    if node.type == "boar":
                        # Check if boar is already discovered
                        # If discovered, skip this action (vil will go idle)
                        if node.discovered:
                            continue
                        # Boar node exists, is valid, and not yet discovered
                        return action
                # Target specified but invalid - skip this action
                continue
            else:
                # No target specified - find first available undiscovered boar
                for node_id, node in state.resources.items():
                    if node.type == "boar" and not node.discovered:
                        # Found an undiscovered boar node - assign it as target
                        action["target"] = node_id
                        return action
                # No undiscovered boar nodes available - skip this action
                continue

        else:
            # For other action types (idle, walk, scout, lure_deer),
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
