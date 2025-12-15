# aoe2_tools/services/sim/io.py

from typing import Dict, Any
from aoe2_tools.services.sim.state import (
    create_default_state,
    apply_starting_overrides,
    GameState,
)
from aoe2_tools.services.sim.actions import (
    parse_actions,
    parse_steps,
    select_action_from_step,
    Action,
)
from aoe2_tools.services.sim.units import Villager, Scout, Building
from aoe2_tools.services.sim.engine import simulate
from aoe2_tools.services.sim.constants import (
    BUILDINGS, UNITS, TECHS, LURE
)
from aoe2_tools.services.sim.engine import _get_walking_time


def _execute_action_from_step(
    unit, action_data, step, state, current_time
):
    """Execute an action from a step and add it to the unit."""
    kind = action_data["kind"]
    instruction_id = action_data.get("id")  # Instruction ID from frontend
    params = action_data["params"]
    target = action_data.get("target")

    # Generate a unique action ID for this execution
    # This allows the same instruction to be executed multiple times
    state.next_action_id += 1
    action_id = f"{unit.id}-action-{state.next_action_id}"

    # Calculate duration
    end = None
    if kind == "build":
        building_type = params.get("building_type")
        if building_type and building_type in BUILDINGS:
            duration = BUILDINGS[building_type]["work"]
            end = current_time + duration
    elif kind == "produce":
        unit_type = params.get("unit_type")
        if unit_type and unit_type in UNITS:
            duration = UNITS[unit_type]["time"]
            end = current_time + duration
    elif kind == "research":
        tech = params.get("tech")
        if tech and tech in TECHS:
            duration = TECHS[tech]["time"]
            end = current_time + duration
    elif kind == "lure_deer":
        end = current_time + LURE["Deer"]["work"]
    elif kind == "lure_boar":
        end = current_time + LURE["Boar"]["work"]
    # gather, idle, walk, scout actions are infinite (end=None)

    # Create Action object
    # Make sure to copy params (which may have _cost_paid) to data
    action_data_dict = dict(params) if params else {}
    # Store instruction_id in data for reference
    if instruction_id:
        action_data_dict["_instruction_id"] = instruction_id
    action = Action(
        kind=kind,
        start=current_time,
        end=end,
        target=target,
        data=action_data_dict,
        action_id=action_id,  # Use generated unique action ID
        step_id=step.get("id"),
    )

    # Track action ID
    state.action_ids[action_id] = unit.id

    # For gather actions, check if we need to add a walking action first
    if kind == "gather":
        # Get the resource type from the target node or params
        resource_type = None
        if target and target in state.resources:
            node = state.resources[target]
            resource_type = node.type
        elif params.get("resource"):
            # Fallback to resource from params
            resource_type = params.get("resource")
            # Map "hunt" resource to "hunt" node type for walking time
            if resource_type == "hunt":
                resource_type = "hunt"
            elif resource_type == "deer":
                resource_type = "hunt"

        if resource_type:
            # Normalize hunt/boar/deer to "hunt" for walking time lookup
            if resource_type in ("boar", "deer"):
                resource_type = "hunt"

            # Find the previous action to determine if it's a resource type
            # change
            previous_resource_type = None
            if unit.actions:
                # Get the last action that has ended or is ending
                for prev_action in reversed(unit.actions):
                    if prev_action.end is None or prev_action.end <= current_time:
                        if prev_action.kind == "gather":
                            # Try to get resource type from previous node
                            if prev_action.target and prev_action.target in state.resources:
                                prev_node = state.resources[prev_action.target]
                                previous_resource_type = prev_node.type
                            # Fallback to resource from action data
                            elif prev_action.data and prev_action.data.get("resource"):
                                previous_resource_type = prev_action.data.get("resource")
                                if previous_resource_type == "deer":
                                    previous_resource_type = "hunt"
                            # Normalize hunt/boar/deer to "hunt"
                            if previous_resource_type in ("boar", "deer"):
                                previous_resource_type = "hunt"
                        break

            # If we're changing resource types (or starting from non-gather),
            # add a walking action
            if previous_resource_type is None or previous_resource_type != resource_type:
                walking_time = _get_walking_time(previous_resource_type,
                                               resource_type)
                if walking_time > 0:
                    # Create walking action
                    walking_action = Action(
                        kind="walking",
                        start=current_time,
                        end=current_time + walking_time,
                        target=target,
                        data={"resource": params.get("resource", resource_type)},
                        action_id=f"{unit.id}-walking-{state.next_action_id}",
                        step_id=step.get("id"),
                    )
                    state.next_action_id += 1
                    state.action_ids[walking_action.action_id] = unit.id
                    unit.add_action(walking_action)

                    # Adjust the gather action start time
                    action.start = current_time + walking_time

    # Add to unit
    unit.add_action(action)


def run_simulation_from_payload(payload: Dict[str, Any]) -> GameState:
    map_data = payload.get("map_data", None)
    starting_state = payload.get("starting_state", {})
    raw_units = payload.get("units", {})
    raw_actions = payload.get("actions", {})
    max_time = int(payload.get("max_time", 900))

    state = create_default_state(map_data)
    state = apply_starting_overrides(state, starting_state)
    
    # Calculate initial population from existing buildings
    # (after units are loaded from payload, we'll recalculate)
    # But first, reset to 0 and recalculate based on actual buildings
    state.population = 0

    # Check if payload includes previous timeline (for preserving blank actions)
    previous_timelines = payload.get("previous_timelines", {})
    
    for uid, udata in raw_units.items():
        utype = udata.get("type")
        if utype == "villager":
            u = Villager(id=uid)
        elif utype == "scout":
            u = Scout(id=uid)
        elif utype == "tc" or utype == "TownCenter":
            # Handle both "tc" (legacy) and "TownCenter" (new)
            # Always use TC-1 as the ID for the Town Center
            # If payload has different ID (tc, tc-1, TC, etc.), use TC-1
            # If TC-1 already exists (from create_default_state), skip creating duplicate
            if "TC-1" in state.units:
                # TC-1 already exists, skip this unit from payload
                continue
            # Normalize to TC-1
            if uid != "TC-1":
                uid = "TC-1"
            u = Building(id=uid, building_type="TownCenter")
        else:
            u = Building(id=uid, building_type=utype)
        
        # Only add if it doesn't already exist
        if uid not in state.units:
            state.add_unit(u)
        
        # Restore blank actions from previous timeline if available
        # Blank actions are simulation artifacts that should be preserved
        if uid in previous_timelines:
            timeline = previous_timelines[uid]
            for action_data in timeline:
                if action_data.get("kind") == "blank":
                    # Restore blank action from previous simulation
                    blank_action = Action(
                        kind="blank",
                        start=action_data.get("start", 0),
                        end=action_data.get("end"),
                        target=action_data.get("target"),
                        data=action_data.get("data", {}),
                    )
                    u.add_action(blank_action)
                    break  # Only restore first blank action

    for uid, actions_raw in raw_actions.items():
        if uid not in state.units:
            # Unit has actions but doesn't exist - likely created during simulation
            # Store actions/steps to be applied when the unit is created
            # This allows assigning actions to units that will be produced (e.g., vil-4)
            if uid.startswith("vil-") or uid.startswith("scout-"):
                # Store pending actions/steps for units that will be created
                # Check if it's steps format or old flat format
                if isinstance(actions_raw, list) and len(actions_raw) > 0:
                    if isinstance(actions_raw[0], dict) and "trigger" in actions_raw[0]:
                        # New steps format - parse and store as steps
                        steps = parse_steps(actions_raw, uid, state)
                        # Store in a way that complete_work can retrieve them
                        # We'll use pending_actions to store the raw data, and
                        # also store parsed steps in unit_steps for later retrieval
                        state.pending_actions[uid] = actions_raw  # Store raw for reference
                        state.unit_steps[uid] = steps  # Store parsed steps
                    else:
                        # Old flat format
                        state.pending_actions[uid] = actions_raw
                else:
                    state.pending_actions[uid] = actions_raw
                continue
            elif uid.startswith("scout-"):
                u = Scout(id=uid)
            elif uid.startswith("tc-") or uid.startswith("TC-"):
                # Convert tc-1 to TC-1, tc-2 to TC-2, etc.
                if uid.startswith("tc-"):
                    parts = uid.split("-")
                    if len(parts) == 2:
                        uid = f"TC-{parts[1]}"
                u = Building(id=uid, building_type="TownCenter")
            else:
                # Try to infer building type from ID (e.g., "House-1" -> "House")
                parts = uid.split("-")
                if len(parts) >= 2:
                    building_type = parts[0]
                    u = Building(id=uid, building_type=building_type)
                else:
                    # Unknown unit type, skip
                    continue
            state.add_unit(u)

        if uid in state.units:
            unit = state.units[uid]
            # Check if actions are in new steps format or old flat format
            if isinstance(actions_raw, list) and len(actions_raw) > 0:
                # Check if it's steps format (has "trigger" key) or flat format
                if isinstance(actions_raw[0], dict) and "trigger" in actions_raw[0]:
                    # New steps format
                    steps = parse_steps(actions_raw, uid, state)
                    state.unit_steps[uid] = steps
                else:
                    # Old flat format - backward compatibility
                    actions = parse_actions(actions_raw, current_time=0)
                    for a in actions:
                        unit.add_action(a)

    # Calculate initial population from existing buildings
    # (TownCenter and House provide population)
    from aoe2_tools.services.sim.constants import BUILDINGS, UNITS
    for unit in state.units.values():
        if unit.type in BUILDINGS:
            population_bonus = BUILDINGS[unit.type].get("population", 0)
            if population_bonus > 0:
                state.population += population_bonus
    
    # Subtract population used by existing units
    # (units consume population when they're created)
    for unit in state.units.values():
        unit_type_key = unit.type.capitalize()
        if unit_type_key in UNITS:
            unit_cost = UNITS[unit_type_key].get("cost", {})
            population_cost = unit_cost.get("population", 0)
            if population_cost > 0:
                state.population -= population_cost
    
    # Process "on_creation" triggers for all units, tracking pending costs
    # This ensures resource checks account for all simultaneous builds
    pending_costs = {"food": 0, "wood": 0, "gold": 0, "stone": 0, "population": 0}
    for uid in state.units.keys():
        if uid not in state.unit_steps:
            continue
        unit = state.units[uid]
        steps = state.unit_steps[uid]
        for step in steps:
            if step["trigger"] == "on_creation":
                selected_action = select_action_from_step(
                    step, state, pending_costs, unit_id=unit.id
                )
                if selected_action:
                    _execute_action_from_step(
                        unit, selected_action, step, state, 0
                    )

    return simulate(state, max_time=max_time)


def serialize_simulation_result(state: GameState) -> Dict[str, Any]:
    out_units = {}
    for uid, u in state.units.items():
        timeline = []
        for a in u.actions:
            # For build actions, restore original target from data if available
            target = a.target
            if a.kind == "build" and a.data:
                original_target = a.data.get("_target_building_id")
                if original_target:
                    target = original_target
            
            timeline_item = {
                "kind": a.kind,
                "start": a.start,
                "end": a.end,
                "target": target,
                "data": a.data,
            }
            # Include action_id if present (for trigger references)
            if a.action_id:
                timeline_item["action_id"] = a.action_id
            timeline.append(timeline_item)
        out_units[uid] = {"type": u.type, "timeline": timeline}

    out_resources = {}
    for rid, r in state.resources.items():
        out_resources[rid] = {
            "type": r.type,
            "subtype": r.subtype,
            "item": r.item,
            "remaining": r.remaining,
            "workers": list(r.workers),
            "decay": r.decay_per_second,
            "rate": r.rate_per_unit,
            "discovered": r.discovered,
        }

    return {
        "time": state.time_series,
        "resources": {
            "food": state.food_series,
            "wood": state.wood_series,
            "gold": state.gold_series,
            "stone": state.stone_series,
            "population": state.population_used_series,
            "populationCap": state.population_cap_series,
        },
        "age": state.age,
        "units": out_units,
        "resource_nodes": out_resources,
    }
