# aoe2_tools/services/sim/engine.py

from aoe2_tools.services.sim.state import GameState
from aoe2_tools.services.sim.units import Unit, Villager, Building
from aoe2_tools.services.sim.resource_nodes import (
    ResourceNode,
    create_build_work_node,
    create_work_node,
)
from aoe2_tools.services.sim.constants import (
    TICK_SECONDS,
    RESOURCE_AMOUNTS,
    LURE,
    BUILDINGS,
    UNITS,
    TECHS,
    WALKING_TIME,
)


def _can_afford(state: GameState, cost: dict) -> bool:
    if not cost:
        return True
    if cost.get("food", 0) > state.food:
        return False
    if cost.get("wood", 0) > state.wood:
        return False
    if cost.get("gold", 0) > state.gold:
        return False
    if cost.get("stone", 0) > state.stone:
        return False
    # Population works like other resources - check if we have enough
    if cost.get("population", 0) > state.population:
        return False
    return True


def _apply_cost(state: GameState, cost: dict):
    if not cost:
        return
    state.food -= cost.get("food", 0)
    state.wood -= cost.get("wood", 0)
    state.gold -= cost.get("gold", 0)
    state.stone -= cost.get("stone", 0)
    # Population works like other resources - consumed when units are created
    state.population -= cost.get("population", 0)


def assign_units_to_nodes(state: GameState):
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if not action or not action.target:
            continue
        # Only assign workers for actions that actually gather/work on nodes
        # Skip lure_boar, lure_deer, scout, idle, walk, etc.
        if action.kind not in ("gather", "build", "produce", "research"):
            continue
        node = state.resources.get(action.target)
        if not node:
            continue
        # Safety check: don't assign workers to undiscovered
        # sheep/hunt/boar nodes
        if (action.kind == "gather" and
                node.type in ("sheep", "hunt", "boar")):
            if not node.discovered:
                continue
        # Special limit for farm nodes: max 1 worker
        if node.type == "farm" and len(node.workers) >= 1:
            continue
        node.add_worker(unit.id)


def clear_all_workers(state: GameState):
    for node in state.resources.values():
        node.workers.clear()


def apply_gather_and_decay(state: GameState):
    # Collect building work nodes to complete (to avoid modifying dict
    # during iteration)
    buildings_to_complete = []

    for node in state.resources.values():
        if node.remaining <= 0:
            continue

        # Only apply decay to discovered nodes (hunt and boar decay only
        # when discovered)
        if node.discovered:
            decay = node.decay_per_second * TICK_SECONDS
        else:
            decay = 0.0
        gather = node.total_work_rate() * TICK_SECONDS

        # Work nodes (produce/research) don't produce resources, just decrement
        if node.type == "work" or node.type == "building_work":
            # Just decrement remaining time based on work rate
            if node.type == "building_work" and len(node.workers) > 0:
                print(f"  Building work node {node.id}: "
                      f"remaining={node.remaining:.2f}, "
                      f"workers={node.workers}, work_rate={gather:.2f}")
            old_remaining = node.remaining
            node.remaining -= gather
            if node.remaining < 0:
                node.remaining = 0
            # If building work node just reached 0 or below, collect it
            # to complete after iteration
            if (node.type == "building_work" and
                    old_remaining > 0 and node.remaining <= 0):
                print(f"  Building work node {node.id} reached 0 "
                      f"(was {old_remaining:.2f}, now {node.remaining:.2f}), "
                      f"will complete after iteration")
                buildings_to_complete.append(node.id)
            continue

        if node.type == "sheep":
            sheep_amount = RESOURCE_AMOUNTS["Sheep"]["food"]
            if node.remaining % sheep_amount != 0:
                node.remaining -= (decay + gather)
            else:
                node.remaining -= gather
        else:
            node.remaining -= (gather + decay)

        if node.remaining < 0:
            gather += node.remaining
            node.remaining = 0

        if node.type in ("sheep", "hunt", "boar", "berries", "farm"):
            state.food += max(gather, 0)
        elif node.type == "wood":
            state.wood += max(gather, 0)
        elif node.type == "gold":
            state.gold += max(gather, 0)
        elif node.type == "stone":
            state.stone += max(gather, 0)

    # Complete any building work nodes that reached 0 during iteration
    for node_id in buildings_to_complete:
        if node_id in state.resources:
            node = state.resources[node_id]
            if node.type == "building_work" and node.remaining <= 0:
                print(f"  Completing building work node {node_id} that "
                      f"reached 0 during gather/decay")
                complete_building(state, node)


def complete_building(state: GameState, node: ResourceNode):
    print(f"complete_building called for node: {node.id}, "
          f"item: {node.item}, subtype: {node.subtype}")
    building_type = node.item
    
    # Special handling for Farm: create resource node, not building
    if building_type == "Farm":
        # Get target resource node ID from subtype
        farm_node_id = node.subtype if node.subtype else None
        if not farm_node_id:
            # Generate if not provided
            farm_count = len([
                n for n in state.resources.values()
                if n.type == "farm"
            ])
            farm_node_id = f"farm-{farm_count + 1}"
        
        # Check if farm node already exists
        if farm_node_id in state.resources:
            print(f"  Farm resource node {farm_node_id} already exists")
        else:
            # Create farm resource node
            from aoe2_tools.services.sim.resource_nodes import create_farm_node
            farm_node = create_farm_node(farm_node_id)
            state.add_resource_node(farm_node)
            print(f"  Created farm resource node: {farm_node_id}")
        
        # Try to assign the builder to the farm if they have a gather:farm action
        # Find the unit that built this farm
        builder_id = None
        for unit in state.units.values():
            for action in unit.actions:
                if (action.kind == "build" and
                        action.target == node.id):
                    builder_id = unit.id
                    break
            if builder_id:
                break
        
        # The step system will automatically re-check and assign gather:farm
        # when the build action completes
        
        del state.resources[node.id]
        return
    
    # Check if target building ID was specified (stored in subtype)
    target_id = None
    if node.subtype and node.subtype.startswith(building_type):
        target_id = node.subtype
        print(f"  Target ID from subtype: {target_id}")

    if target_id and target_id in state.units:
        # Target building already exists (from payload) - just mark as
        # complete, don't create a new one
        print(f"  Target building {target_id} already exists, "
              f"skipping creation")
        # Note: Population should already be accounted for in initial state
        # if building exists from payload
        pass
    else:
        # Create new building
        if target_id:
            # Use specified target ID
            new_id = target_id
            print(f"  Using specified target ID: {new_id}")
        else:
            # Generate ID based on count
            # Special handling for TownCenter - use "TC" prefix
            if building_type == "TownCenter":
                count = len([
                    u for u in state.units.values()
                    if u.type == "TownCenter"
                ])
                new_id = f"TC-{count + 1}"
            else:
                count = len([
                    u for u in state.units.values()
                    if u.type == building_type
                ])
                new_id = f"{building_type}-{count + 1}"
            print(f"  Generated new ID: {new_id} "
                  f"(count: {count})")

        # Only create if it doesn't already exist
        if new_id not in state.units:
            print(f"  Creating building: {new_id} of type {building_type}")
            b = Building(id=new_id, building_type=building_type)
            
            # Find the build action that created this work node to get timing
            build_start = 0
            build_end = state.time
            for unit in state.units.values():
                for action in unit.actions:
                    if (action.kind == "build" and
                            action.target == node.id and
                            action.end is not None):
                        # Found the build action that created this work node
                        build_start = action.start
                        build_end = action.end
                        break
                if build_end == state.time and build_start > 0:
                    break
            
            # Create building timeline: blank -> build -> (existing actions)
            from aoe2_tools.services.sim.actions import Action
            
            # Add blank action from 0 to build start
            if build_start > 0:
                blank_action = Action(
                    kind="blank",
                    start=0,
                    end=build_start,
                    target=None,
                    data={},
                )
                b.add_action(blank_action)
            
            # Add build action during building time
            build_action = Action(
                kind="build",
                start=build_start,
                end=build_end,
                target=new_id,
                data={"building_type": building_type},
            )
            b.add_action(build_action)
            
            # If building has steps/actions from payload, they will be added
            # after the build completes. Check if building has pending actions
            # and adjust their start times to be after build_end
            if new_id in state.pending_actions:
                # Building has actions from payload - they'll be processed
                # after it's added to state. We'll need to adjust their times
                # in the step system or when they're executed.
                pass
            
            state.add_unit(b)
            
            # If building has steps, process them and adjust action start times
            if new_id in state.unit_steps:
                # Building has steps - actions will be executed via step system
                # They should start after build_end, which will be handled
                # when actions are selected from steps
                pass
            
            # If building already has actions (from payload), adjust their
            # start times to be after build_end
            for action in b.actions:
                if action.kind != "build" and action.kind != "blank":
                    # Adjust action to start after build completes
                    if action.start < build_end:
                        action.start = build_end
                        # Recalculate end time if it's a finite action
                        if action.end is not None and action.start != action.end:
                            duration = action.end - action.start
                            action.end = action.start + duration
            
            # Update population when TownCenter or House is completed
            if building_type in ("TownCenter", "House"):
                population_bonus = BUILDINGS.get(building_type, {}).get("population", 0)
                if population_bonus > 0:
                    state.population += population_bonus
                    print(f"  Population increased by {population_bonus} "
                          f"(now {state.population})")
            
            print(f"  Building {new_id} added to state with timeline "
                  f"(blank: 0-{build_start}, build: {build_start}-{build_end})")
        else:
            print(f"  Building {new_id} already exists, skipping creation")

    # Don't mark build actions as executed here - let the step system
    # handle it. This allows continuous building (like produce actions).
    # The step will re-check and select the next available action.

    del state.resources[node.id]


def complete_work(state: GameState, node: ResourceNode):
    print(f"complete_work called for node: {node.id}, subtype: {node.subtype}")
    if node.subtype == "produce":
        unit_type = node.item
        if unit_type == "Villager":
            # Count existing villagers (type is lowercase "villager")
            # Find the highest villager number to get the next ID
            max_vil_num = 0
            for u in state.units.values():
                if u.type == "villager" and u.id.startswith("vil-"):
                    try:
                        vil_num = int(u.id.split("-")[1])
                        if vil_num > max_vil_num:
                            max_vil_num = vil_num
                    except (ValueError, IndexError):
                        pass
            new_id = f"vil-{max_vil_num + 1}"
            # Always create a new unit - don't reuse existing ones
            # (existing ones from payload are initial units, not produced ones)
            new_unit = Villager(id=new_id)
            state.add_unit(new_unit)
        else:
            # For other units, find the highest number to get the next ID
            max_num = 0
            prefix = unit_type
            for u in state.units.values():
                if u.type == unit_type and u.id.startswith(f"{prefix}-"):
                    try:
                        num = int(u.id.split("-")[1])
                        if num > max_num:
                            max_num = num
                    except (ValueError, IndexError):
                        pass
            new_id = f"{unit_type}-{max_num + 1}"
            # Always create a new unit when production completes
            # Don't reuse existing ones from payload
            new_unit = Unit(
                id=new_id,
                type=unit_type,
                allowed_actions={
                    "idle",
                    "walk",
                    "gather",
                    "build",
                    "lure_deer",
                    "lure_boar",
                    "produce",
                    "research",
                    "blank",
                },
            )
            state.add_unit(new_unit)

        # Insert a blank action from time 0 to production completion
        # This prevents the unit from doing anything before it's created
        # Only add if it doesn't already exist (preserve from previous sim)
        has_blank_action = False
        for action in new_unit.actions:
            if action.kind == "blank" and action.start == 0:
                has_blank_action = True
                # Update end time to current production completion time
                action.end = state.time
                break

        if not has_blank_action:
            from aoe2_tools.services.sim.actions import Action
            blank_action = Action(
                kind="blank",
                start=0,
                end=state.time,
                target=None,
                data={},
            )
            new_unit.add_action(blank_action)

        # Apply any pending actions/steps for this unit
        # Check if we have steps (new format) or actions (old format)
        if new_id in state.unit_steps:
            # Steps format - steps are already parsed and stored
            # Process "on_creation" triggers after blank action
            # This ensures the blank action is preserved and actions
            # start after it
            from aoe2_tools.services.sim.actions import select_action_from_step
            from aoe2_tools.services.sim.io import _execute_action_from_step
            for step in state.unit_steps[new_id]:
                if step["trigger"] == "on_creation":
                    selected_action = select_action_from_step(step, state, unit_id=new_id)
                    if selected_action:
                        # Start action after blank action ends
                        _execute_action_from_step(
                            new_unit, selected_action, step, state, state.time
                        )
                        break  # Only process first "on_creation" step
        elif new_id in state.pending_actions:
            # Old flat format - parse and add actions
            from aoe2_tools.services.sim.actions import parse_actions
            actions = parse_actions(
                state.pending_actions[new_id],
                current_time=state.time
            )
            for a in actions:
                new_unit.add_action(a)
            del state.pending_actions[new_id]

        del state.resources[node.id]

    elif node.subtype == "research":
        tech = node.item
        if tech == "Feudal":
            state.age = "Feudal"
        elif tech == "Castle":
            state.age = "Castle"
        del state.resources[node.id]


def _get_walking_time(previous_resource_type, next_resource_type: str) -> int:
    """Get walking time based on previous and next resource types.

    Args:
        previous_resource_type: The resource type the villager was gathering
                                (None if coming from idle/other action)
        next_resource_type: The resource type the villager is moving to

    Returns:
        Walking time in seconds
    """
    # Normalize resource types
    # Map node types to resource types for walking time lookup
    resource_map = {
        "wood": "wood",
        "gold": "gold",
        "stone": "stone",
        "berries": "berries",
        "hunt": "hunt",
        "boar": "hunt",  # Boar uses hunt walking time
        "deer": "hunt",  # Deer uses hunt walking time
        "sheep": "sheep",
        "farm": "farm",
    }

    next_resource = resource_map.get(next_resource_type, "wood")
    if next_resource not in WALKING_TIME:
        return 1  # Default to 1 second if not found

    # If previous resource is None or different type, use "start" time
    # If same resource type, use "transition" time
    if (previous_resource_type is None or
            resource_map.get(previous_resource_type) != next_resource):
        return WALKING_TIME[next_resource]["start"]
    else:
        return WALKING_TIME[next_resource]["transition"]


def handle_depleted_resource(state: GameState, node: ResourceNode):
    """When a resource node is depleted, transition villagers to next node.

    Works for all gatherable resources: sheep, wood, gold, stone, berries, etc.
    """
    # Only handle gatherable resources (not work nodes or building_work)
    if node.type in ("work", "building_work") or node.remaining > 0:
        return

    # Find villagers currently gathering from this node
    # Check all actions, not just current_action, because the action might
    # have already been processed but the node is still being checked
    villagers_to_transition = []
    for unit in state.units.values():
        if unit.type != "villager":
            continue
        # Check current action first
        action = unit.current_action(state.time)
        if action and action.kind == "gather" and action.target == node.id:
            villagers_to_transition.append(unit)
        else:
            # Also check all actions in case current_action doesn't catch it
            # (e.g., if action just ended or node was deleted)
            for a in unit.actions:
                if (a.kind == "gather" and a.target == node.id and
                        a.start <= state.time and
                        (a.end is None or a.end > state.time)):
                    if unit not in villagers_to_transition:
                        villagers_to_transition.append(unit)
                    break

    if not villagers_to_transition:
        return

    # Special handling for farm depletion: trigger building new farm
    if node.type == "farm":
        for unit in villagers_to_transition:
            # Find current gather action targeting this node
            current_action = unit.current_action(state.time)
            if not current_action:
                continue

            # End the current gather action
            if current_action.end is None:
                current_action.end = state.time

            # Mark action as completed
            if current_action.action_id:
                state.completed_actions.add(current_action.action_id)

            # Re-check step to trigger building new farm
            if current_action.step_id and unit.id in state.unit_steps:
                step = next(
                    (s for s in state.unit_steps[unit.id]
                     if s["id"] == current_action.step_id),
                    None
                )
                if step:
                    from aoe2_tools.services.sim.actions import (
                        select_action_from_step
                    )
                    from aoe2_tools.services.sim.io import (
                        _execute_action_from_step
                    )
                    # Mark the completed action as executed
                    if (current_action.action_id and
                            current_action.kind != "produce"):
                        if "executed_actions" not in step:
                            step["executed_actions"] = set()
                        step["executed_actions"].add(
                            current_action.action_id
                        )
                    # Re-check step for next action (will build new farm)
                    selected_action = select_action_from_step(
                        step, state, unit_id=unit.id
                    )
                    if selected_action:
                        _execute_action_from_step(
                            unit, selected_action, step, state, state.time
                        )
        return

    # Find next available node of the same type
    next_nodes = [
        n for n in state.resources.values()
        if (n.type == node.type and n.remaining > 0 and
            n.id != node.id and n.discovered)
    ]

    from aoe2_tools.services.sim.actions import Action

    for unit in villagers_to_transition:
        # Find current gather action targeting this node
        current_action = unit.current_action(state.time)
        if not current_action:
            continue

        # End the current gather action
        if current_action.end is None:
            current_action.end = state.time

        # Mark action as completed
        if current_action.action_id:
            state.completed_actions.add(current_action.action_id)

        # If action came from a step, re-check the step for next action
        if current_action.step_id and unit.id in state.unit_steps:
            step = next(
                (s for s in state.unit_steps[unit.id]
                 if s["id"] == current_action.step_id),
                None
            )
            if step:
                from aoe2_tools.services.sim.actions import (
                    select_action_from_step
                )
                from aoe2_tools.services.sim.io import (
                    _execute_action_from_step
                )

                # Mark the completed action as executed (except produce)
                # Produce actions can be queued multiple times
                if (current_action.action_id and
                        current_action.kind != "produce"):
                    if "executed_actions" not in step:
                        step["executed_actions"] = set()
                    step["executed_actions"].add(
                        current_action.action_id
                    )

                # Find next available action (will skip executed ones)
                # Produce actions can be queued multiple times
                selected_action = select_action_from_step(step, state, unit_id=unit.id)
                if selected_action:
                    # Execute the next action
                    _execute_action_from_step(
                        unit, selected_action, step, state, state.time
                    )
                    continue  # Skip old behavior
                else:
                    # No action available from step - villager should go idle
                    # Add an idle action so the step system can re-check
                    # in the next tick
                    idle_action = Action(
                        kind="idle",
                        start=state.time,
                        end=None,  # Infinite idle - step system will re-check
                        target=None,
                        data={},
                        action_id=f"{unit.id}-idle-{state.next_action_id}",
                        step_id=step["id"],
                    )
                    state.next_action_id += 1
                    unit.add_action(idle_action)
                    continue

        # Old behavior: transition to next node of same type
        # (backward compatibility - only if not using step system)
        if next_nodes:
            # Sort by ID to get consistent ordering
            next_nodes.sort(key=lambda n: n.id)
            next_node = next_nodes[0]

            # Determine resource type for gather action
            resource_type = node.type
            if resource_type == "hunt":
                # Use "deer" for hunt nodes in gather actions
                resource_type = "deer"

            # Get walking time (transition since same resource type)
            walking_time = _get_walking_time(node.type, next_node.type)

            # Add walking action, then gather
            walking_action = Action(
                kind="walking",
                start=state.time,
                end=state.time + walking_time,
                target=next_node.id,
                data={"resource": resource_type},
            )
            unit.add_action(walking_action)

            # Add new gather action for next node
            gather_action = Action(
                kind="gather",
                start=state.time + walking_time,
                end=None,
                target=next_node.id,
                data={"resource": resource_type},
            )
            unit.add_action(gather_action)
        else:
            # No more nodes of this type available - idle indefinitely
            idle_action = Action(
                kind="idle",
                start=state.time,
                end=None,  # Infinite idle
                target=None,
                data={},
            )
            unit.add_action(idle_action)


def complete_zero_remaining_nodes(state: GameState):
    completed = []
    for node in state.resources.values():
        if node.remaining <= 0:
            completed.append(node.id)

    for nid in completed:
        # Check if node still exists (might have been deleted by
        # previous completion)
        if nid not in state.resources:
            continue
        node = state.resources[nid]
        if node.type == "building_work":
            print(f"complete_zero_remaining_nodes: completing building "
                  f"work node {nid} at time {state.time}, "
                  f"remaining: {node.remaining}, workers: {node.workers}")
            # Find any unit that has a build action targeting this work node
            # and mark the action as ended if it hasn't ended yet
            for unit in state.units.values():
                for action in unit.actions:
                    if (action.kind == "build" and action.target == nid and
                            action.end is not None and
                            state.time < action.end):
                        # Work node completed before action end time
                        # Set action end to current time so it's marked
                        # as ended
                        print(f"  Building work node completed early, "
                              f"ending action for {unit.id} "
                              f"at {state.time}")
                        action.end = state.time
            complete_building(state, node)
        elif node.type == "work":
            print(f"complete_zero_remaining_nodes: completing work node "
                  f"{nid} at time {state.time}")
            complete_work(state, node)
        elif node.type in ("sheep", "wood", "gold", "stone", "berries",
                           "hunt", "boar", "farm"):
            # Handle resource depletion before deleting
            # This transitions villagers to next node or makes them idle
            handle_depleted_resource(state, node)
            if nid in state.resources:
                del state.resources[nid]
        else:
            if nid in state.resources:
                del state.resources[nid]


def _apply_lure_deer(state: GameState, unit, action):
    if action.data.get("_lure_done"):
        return

    dur = LURE["Deer"]["work"]
    if state.time < action.start + dur:
        return

    deer_nodes = [n for n in state.resources.values() if n.type == "hunt"]
    if not deer_nodes:
        return

    node = deer_nodes[0]
    deer_amount = RESOURCE_AMOUNTS["Deer"]["food"]
    # Allow up to state.deer_count deer to be lured (from map data)
    if state.deer_count > 0:
        max_food = state.deer_count * deer_amount
    else:
        max_food = 4 * deer_amount
    node.remaining = min(node.remaining + deer_amount, max_food)
    node.discovered = True
    action.data["_lure_done"] = True


def _apply_lure_boar(state: GameState, unit, action):
    """Apply lure boar action to a specific boar node.

    The action should have a target specifying which boar node to lure.
    When complete, the villager will go idle (handled by step system).
    """
    if action.data.get("_lure_done"):
        return

    dur = LURE["Boar"]["work"]
    if state.time < action.start + dur:
        return

    # Use the target boar node from the action
    target_boar_id = action.target
    if not target_boar_id:
        # No target specified - can't lure
        return

    if target_boar_id not in state.resources:
        # Target boar node doesn't exist
        return

    node = state.resources[target_boar_id]
    if node.type != "boar":
        # Target is not a boar node
        return

    boar_amount = RESOURCE_AMOUNTS["Boar"]["food"]
    # Allow up to state.boar_count boar to be lured (from map data)
    if state.boar_count > 0:
        max_food = state.boar_count * boar_amount
    else:
        max_food = 2 * boar_amount
    node.remaining = min(node.remaining + boar_amount, max_food)
    node.discovered = True
    action.data["_lure_done"] = True


def _apply_scout(state: GameState, unit, action):
    """Apply scout action to discover sheep nodes over time.

    Discovery schedule:
    - At 10 seconds: 4 sheep discovered
    - At 100 seconds (10 + 90): 2 more sheep (total 6)
    - At 190 seconds (10 + 180): 2 more sheep (total 8)

    Inserts "discovered_sheep" actions into the timeline when discoveries
    occur.
    """
    if unit.type != "scout":
        return

    # Initialize discovered count tracking in action data
    if "_sheep_discovered_count" not in action.data:
        action.data["_sheep_discovered_count"] = 0

    # Track the original scouting start time (first scout action in sequence)
    # This allows discovery times to be calculated from the start of scouting,
    # not from when the current scout action started
    if "_original_scout_start" not in action.data:
        action.data["_original_scout_start"] = action.start

    original_start = action.data["_original_scout_start"]

    # Calculate how long the scout has been scouting from the original start
    scouting_duration = state.time - original_start

    # Get all sheep nodes (both discovered and undiscovered) for counting
    all_sheep_nodes = [
        n for n in state.resources.values()
        if n.type == "sheep"
    ]
    all_sheep_nodes.sort(key=lambda n: n.id)
    total_sheep = len(all_sheep_nodes)

    # Get only undiscovered sheep nodes for actual discovery
    sheep_nodes = [
        n for n in all_sheep_nodes
        if not n.discovered
    ]

    # Determine how many sheep should be discovered at this point
    # This is based on total sheep count, not just undiscovered
    target_discovered = 0
    discovery_time = None

    if scouting_duration >= 190:  # 3 minutes 10 seconds
        target_discovered = total_sheep
        discovery_time = original_start + 190
    elif scouting_duration >= 100:  # 1 minute 40 seconds
        target_discovered = min(6, total_sheep)
        discovery_time = original_start + 100
    elif scouting_duration >= 10:  # 10 seconds
        target_discovered = min(4, total_sheep)
        discovery_time = original_start + 10

    # Check if we need to discover new sheep
    # Only trigger discovery at the exact discovery time to avoid duplicates
    current_discovered = action.data["_sheep_discovered_count"]
    new_discoveries = target_discovered - current_discovered

    # Only process discovery if we're at the exact discovery time
    # and haven't already processed this discovery
    if (new_discoveries > 0 and discovery_time and
            state.time == discovery_time and
            action.data.get("_last_discovery_time") != discovery_time):
        from aoe2_tools.services.sim.actions import Action
        current_time = discovery_time

        # End the current scout action before discoveries
        action.end = discovery_time

        # Add discovered_sheep actions for each newly discovered sheep
        # Each discovery concludes the scout action
        for i in range(new_discoveries):
            if i < len(sheep_nodes):
                sheep_node = sheep_nodes[i]
                sheep_node.discovered = True

                # Create discovered_sheep action (0 duration)
                discovered_action = Action(
                    kind="discovered_sheep",
                    start=current_time,
                    end=current_time,  # 0 duration
                    target=sheep_node.id,
                    data={"sheep_id": sheep_node.id},
                    action_id=f"{unit.id}-discovered-{sheep_node.id}",
                    step_id=action.step_id,
                )
                unit.add_action(discovered_action)

        # Start a new scout action after all discoveries
        # Preserve the original scout start time for proper discovery timing
        if target_discovered < total_sheep:
            # More discoveries possible, start a new scout action
            next_scout_action = Action(
                kind="scout",
                start=current_time,
                end=None,  # Infinite until next discovery
                target=None,
                data={
                    "_sheep_discovered_count": target_discovered,
                    "_original_scout_start": original_start,
                },
                action_id=f"{unit.id}-scout-{state.next_action_id}",
                step_id=action.step_id,
            )
            state.next_action_id += 1
            unit.add_action(next_scout_action)
        else:
            # All sheep discovered, continue scouting indefinitely
            next_scout_action = Action(
                kind="scout",
                start=current_time,
                end=None,  # Infinite
                target=None,
                data={
                    "_sheep_discovered_count": target_discovered,
                    "_original_scout_start": original_start,
                },
                action_id=f"{unit.id}-scout-{state.next_action_id}",
                step_id=action.step_id,
            )
            state.next_action_id += 1
            unit.add_action(next_scout_action)

        # Update the count and mark this discovery time as processed
        action.data["_sheep_discovered_count"] = target_discovered
        action.data["_last_discovery_time"] = discovery_time


def _apply_produce(state: GameState, unit, action):
    if action.data.get("_work_created"):
        return
    unit_type = action.data.get("unit_type")
    if not unit_type:
        return

    data = UNITS.get(unit_type)
    if not data:
        return
    cost = data.get("cost", {})

    # If cost was already paid during action selection, skip cost deduction
    if not action.data.get("_cost_paid"):
        if not _can_afford(state, cost):
            return
        _apply_cost(state, cost)

    # Generate unique work node ID using action start time and action_id
    # This ensures each queued produce action gets its own work node,
    # even if they share the same action_id (from the same step)
    # Use a combination of unit ID, action start time, and action_id
    # to ensure uniqueness
    if action.action_id:
        # Include start time to make it unique for each queued instance
        work_id = f"work-{unit.id}-{action.start}-{action.action_id}"
    else:
        work_id = f"work-{unit.id}-{state.time}"

    print(f"Creating work node: {work_id} for action "
          f"starting at {action.start}, current time: {state.time}")

    wn = create_work_node(
        id=work_id,
        subtype="produce",
        item=unit_type,
    )
    # Adjust remaining time if work node is created after action started
    # (e.g., if action started at time 25 but work node created at time 26)
    if action.start < state.time:
        elapsed = state.time - action.start
        wn.remaining = max(0, wn.remaining - elapsed)
        print(f"  Work node created late, adjusting remaining: "
              f"{wn.remaining + elapsed} -> {wn.remaining}")
    wn.add_worker(unit.id)
    state.add_resource_node(wn)
    action.target = work_id
    action.data["_work_created"] = True
    print(f"  Work node created, action.target set to: "
          f"{action.target}, remaining: {wn.remaining}")


def _apply_research(state: GameState, unit, action):
    if action.data.get("_work_created"):
        return
    tech = action.data.get("tech")
    if not tech:
        return

    data = TECHS.get(tech)
    if not data:
        return
    cost = data.get("cost", {})

    if not _can_afford(state, cost):
        return

    # Cancel any ongoing produce actions for this unit
    # When research starts, production must stop
    current_action = unit.current_action(state.time)
    if current_action and current_action.kind == "produce":
        # End the produce action
        if current_action.end is None:
            current_action.end = state.time
        # Remove the work node if it exists
        if current_action.target and current_action.target in state.resources:
            work_node = state.resources[current_action.target]
            # Remove worker from node
            if unit.id in work_node.workers:
                work_node.workers.remove(unit.id)
            # Delete the work node (cancels production)
            del state.resources[current_action.target]
        # Mark action as completed
        if current_action.action_id:
            state.completed_actions.add(current_action.action_id)
        # Mark in step if applicable
        if current_action.step_id and unit.id in state.unit_steps:
            for step in state.unit_steps[unit.id]:
                if step["id"] == current_action.step_id:
                    if "executed_actions" not in step:
                        step["executed_actions"] = set()
                    step["executed_actions"].add(current_action.action_id)
                    break

    # Also check for any other produce actions that haven't started yet
    # but are scheduled to start after this research
    for future_action in unit.actions:
        if (future_action.kind == "produce" and
                future_action.start > state.time and
                future_action.end is None):
            # Cancel future produce actions by ending them immediately
            # This prevents them from starting
            future_action.end = state.time
            if future_action.action_id:
                state.completed_actions.add(future_action.action_id)

    _apply_cost(state, cost)

    work_id = f"research-{unit.id}-{state.time}"
    wn = create_work_node(
        id=work_id,
        subtype="research",
        item=tech,
    )
    wn.add_worker(unit.id)
    state.add_resource_node(wn)
    action.target = work_id
    action.data["_work_created"] = True


def _apply_build(state: GameState, unit, action):
    if action.data.get("_work_created"):
        return

    # If building already exists, skip the build work but keep action
    # in timeline
    if action.data.get("_building_already_exists"):
        # Mark as work created so it doesn't try to build again
        action.data["_work_created"] = True
        return

    btype = action.data.get("building_type")
    if not btype:
        return

    data = BUILDINGS.get(btype)
    if not data:
        return
    cost = data.get("cost", {})

    # Special handling for Farm: create work node targeting a resource node
    if btype == "Farm":
        # Get target resource node ID from action data
        target_resource_node = action.data.get("target_resource_node")
        if not target_resource_node:
            # Generate farm node ID
            farm_count = len([
                n for n in state.resources.values()
                if n.type == "farm"
            ])
            target_resource_node = f"farm-{farm_count + 1}"
            action.data["target_resource_node"] = target_resource_node

        # Check if cost was already paid
        if not action.data.get("_cost_paid"):
            if not _can_afford(state, cost):
                return
            _apply_cost(state, cost)
            action.data["_cost_paid"] = True

        # Check if there's already a work node for this farm resource node
        existing_node = None
        for node_id, node in state.resources.items():
            if (node.type == "building_work" and
                    node.item == "Farm" and
                    node.subtype == target_resource_node):
                existing_node = node
                break

        if existing_node:
            # Join existing build task - no cost, reduced work rate
            if action.data.get("_cost_paid"):
                # Refund the cost
                state.food += cost.get("food", 0)
                state.wood += cost.get("wood", 0)
                state.gold += cost.get("gold", 0)
                state.stone += cost.get("stone", 0)
                action.data["_cost_paid"] = False

            # Add worker to existing node
            existing_node.add_worker(unit.id)

            # Calculate when the building will complete
            work_rate = existing_node.total_work_rate()
            remaining_work = existing_node.remaining
            if work_rate > 0:
                time_to_complete = remaining_work / work_rate
                new_end_time = state.time + time_to_complete
                action.end = new_end_time

                # Adjust end times for all other villagers working on this build
                for other_unit in state.units.values():
                    for other_action in other_unit.actions:
                        if (other_action.kind == "build" and
                                other_action.target == existing_node.id and
                                other_action.end is not None and
                                other_action.end > new_end_time):
                            other_action.end = new_end_time
            else:
                action.end = action.start + data.get("work", 15)

            action.target = existing_node.id
            action.data["_work_created"] = True
            return

        # Create new build work node for farm
        if action.action_id:
            work_id = (f"farm-work-{target_resource_node}-{unit.id}-"
                      f"{action.start}-{action.action_id}")
        else:
            work_id = f"farm-work-{target_resource_node}-{unit.id}-{action.start}"

        node = create_build_work_node(work_id, btype)
        node.item = btype
        # Store target resource node ID in subtype
        node.subtype = target_resource_node

        # Adjust remaining time if work node is created after action started
        if action.start < state.time:
            elapsed = state.time - action.start
            node.remaining = max(0, node.remaining - elapsed)

        node.add_worker(unit.id)
        state.add_resource_node(node)
        action.target = work_id
        action.data["_work_created"] = True
        return

    # Store original target building ID before overwriting
    original_target = action.target
    if original_target:
        action.data["_target_building_id"] = original_target

    # Check if a work node already exists for this target building
    # (multiple villagers can join the same build task)
    existing_node = None
    if original_target:
        # Search for existing building work node with the same target
        for node_id, node in state.resources.items():
            if (node.type == "building_work" and
                    node.item == btype and
                    node.subtype == original_target):
                existing_node = node
                break

    if existing_node:
        # Join existing build task - no cost, reduced work rate
        # If cost was already paid during action selection, refund it
        # (since joining an existing build shouldn't cost resources)
        if action.data.get("_cost_paid"):
            # Refund the cost
            state.food += cost.get("food", 0)
            state.wood += cost.get("wood", 0)
            state.gold += cost.get("gold", 0)
            state.stone += cost.get("stone", 0)
            action.data["_cost_paid"] = False

        # Add worker to existing node
        existing_node.add_worker(unit.id)

        # Calculate when the building will complete based on remaining work
        # and current work rate (with the new worker)
        work_rate = existing_node.total_work_rate()
        remaining_work = existing_node.remaining
        if work_rate > 0:
            time_to_complete = remaining_work / work_rate
            new_end_time = state.time + time_to_complete
            # Set action end time to when building will complete
            action.end = new_end_time

            # Also adjust end times for all other villagers working
            # on this build
            for other_unit in state.units.values():
                for other_action in other_unit.actions:
                    if (other_action.kind == "build" and
                            other_action.target == existing_node.id and
                            other_action.end is not None and
                            other_action.end > new_end_time):
                        # This villager is also working on the same build
                        # Adjust their end time to match new completion time
                        other_action.end = new_end_time
        else:
            # Fallback: use full duration if work rate is 0
            action.end = action.start + data.get("work", 25)

        # Set target to existing work_id for assignment logic
        action.target = existing_node.id
        action.data["_work_created"] = True
    else:
        # Create new build task - pay cost and create new work node
        # If cost was already paid during action selection, skip cost deduction
        if not action.data.get("_cost_paid"):
            if not _can_afford(state, cost):
                return
            _apply_cost(state, cost)

        # Generate unique work_id using action start time and action_id
        # This ensures each build action gets its own work node,
        # even if multiple units build the same building type
        # Use action.start instead of state.time to handle actions that
        # start in the future (e.g., second action in timeline)
        if action.action_id:
            work_id = (f"build-{btype}-{unit.id}-{action.start}-"
                       f"{action.action_id}")
        else:
            work_id = f"build-{btype}-{unit.id}-{action.start}"
        node = create_build_work_node(work_id, btype)
        node.item = btype
        # Store target building ID in work node for completion
        if original_target:
            node.subtype = original_target  # Reuse subtype field for target ID
        # Adjust remaining time if work node is created after action started
        # (e.g., if action started at time 25 but work node created at time 26)
        if action.start < state.time:
            elapsed = state.time - action.start
            node.remaining = max(0, node.remaining - elapsed)
        node.add_worker(unit.id)
        state.add_resource_node(node)
        # Set target to work_id for assignment logic
        # Original target is stored in action.data["_target_building_id"]
        action.target = work_id
        action.data["_work_created"] = True


def perform_special_actions(state: GameState):
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if not action:
            continue

        # Debug: check for lure_boar actions that should be processed
        if action.kind == "lure_boar":
            print(f"DEBUG: perform_special_actions: unit {unit.id}, "
                  f"action.kind={action.kind}, state.time={state.time}, "
                  f"action.start={action.start}, action.end={action.end}, "
                  f"target={action.target}")

        # Check if current build action is still valid
        # If target building already exists, cancel and re-check step
        if (action.kind == "build" and action.step_id and
                unit.id in state.unit_steps):
            target = action.data.get("_target_building_id") or action.target
            # Check if target building already exists (was built)
            if target and target in state.units:
                # Building already exists, this action is invalid
                # Mark as executed and re-check step for next action
                step = next(
                    (s for s in state.unit_steps[unit.id]
                     if s["id"] == action.step_id),
                    None
                )
                if step:
                    # Mark this action as executed
                    if action.action_id:
                        if "executed_actions" not in step:
                            step["executed_actions"] = set()
                        step["executed_actions"].add(
                            action.action_id
                        )

                    # End the current action
                    if action.end is None:
                        action.end = state.time
                    unit.current_action_index += 1

                    # Re-check step for next available action
                    from aoe2_tools.services.sim.actions import (
                        select_action_from_step
                    )
                    from aoe2_tools.services.sim.io import (
                        _execute_action_from_step
                    )
                    selected_action = select_action_from_step(step, state, unit_id=unit.id)
                    if selected_action:
                        _execute_action_from_step(
                            unit, selected_action, step, state, state.time
                        )
                    continue  # Skip applying this build action

        if action.kind == "lure_deer":
            _apply_lure_deer(state, unit, action)
        elif action.kind == "lure_boar":
            _apply_lure_boar(state, unit, action)
        elif action.kind == "scout":
            _apply_scout(state, unit, action)
        elif action.kind == "produce":
            _apply_produce(state, unit, action)
        elif action.kind == "research":
            _apply_research(state, unit, action)
        elif action.kind == "build":
            _apply_build(state, unit, action)


def advance_timelines(state: GameState):
    units_with_ended_actions = []
    for unit in state.units.values():
        # Check for actions that just ended (before getting current_action)
        # This handles cases where current_action() returns None because
        # the action has ended
        ended_action = None
        if unit.actions:
            # Look for an action that ended at this exact time
            # Only process actions that ended at the exact current time,
            # not all past actions
            for a in unit.actions:
                if a.end is not None and state.time == a.end:
                    # This action ended at the exact current time
                    if (ended_action is None or
                            (a.end is not None and
                             (ended_action.end is None or
                              a.end > ended_action.end))):
                        ended_action = a

        action = unit.current_action(state.time)
        if action is None:
            # Unit has no current action - check if there are future actions
            # or if we should check steps for new action
            has_future_actions = False
            if unit.actions:
                for a in unit.actions:
                    if a.start > state.time:
                        has_future_actions = True
                        break
                    if (a.start <= state.time and
                            (a.end is None or a.end > state.time)):
                        # There's an action that should be active but isn't
                        # This shouldn't happen, but if it does,
                        # don't add new actions
                        has_future_actions = True
                        break

            # If we found an ended action, process it
            if ended_action:
                action = ended_action
            else:
                if not has_future_actions:
                    # No future actions and no current action - check steps
                    _check_active_steps_for_unit(state, unit)
                continue
        elif action.kind == "idle" and unit.id in state.unit_steps:
            # Unit is idle but has steps - continuously re-check steps
            # This allows actions to become available (e.g., sheep discovered)
            # Remove the idle action so we can try to find a new action
            # Only do this if the idle action was added by the step system
            # (has a step_id) or if it's an infinite idle
            if action.step_id or action.end is None:
                # Remove the idle action and re-check steps
                unit.actions.remove(action)
                # Reset action index if needed
                if unit.current_action_index >= len(unit.actions):
                    unit.current_action_index = max(0, len(unit.actions) - 1)
                _check_active_steps_for_unit(state, unit)
                continue
        elif (action and action.end is None and
              unit.id in state.unit_steps):
            # Unit has an infinite action (gather, scout, etc.) and has steps
            # Check every tick if a higher priority action has become available
            # This allows switching from lower priority to higher priority
            _check_priority_switch(state, unit, action)
        # Only process actions that ended at the exact current time
        # This prevents processing the same action multiple times
        if action.end is not None and state.time == action.end:
            print(f"Action ending check: {action.kind} for {unit.id} at "
                  f"{state.time}, action.end={action.end}, "
                  f"target={action.target}")
            # For produce/research actions, complete the work node
            # when action ends (complete immediately, not wait for next tick)
            if action.kind in ("produce", "research") and action.target:
                print(f"Action ending: {action.kind} at {state.time}, "
                      f"looking for work node: {action.target}")
                work_node = state.resources.get(action.target)
                if work_node and work_node.type == "work":
                    print("  Found work node, completing it")
                    # Complete the work node immediately
                    # This ensures units are created as soon as production
                    # completes, not waiting for the next tick
                    # Note: complete_work deletes the node from
                    # state.resources, so it won't be processed again
                    complete_work(state, work_node)
                elif not work_node:
                    # Work node not found - this shouldn't happen
                    # but if it does, try to find it by searching
                    # all work nodes
                    print(f"WARNING: Work node {action.target} not found "
                          f"for {action.kind} action ending at "
                          f"{state.time}")
                    print(f"  Action start: {action.start}, "
                          f"end: {action.end}")
                    work_nodes = [
                        nid for nid, n in state.resources.items()
                        if n.type == 'work'
                    ]
                    print(f"  Available work nodes: {work_nodes}")
                else:
                    print(f"  Work node found but wrong type: "
                          f"{work_node.type if work_node else 'None'}")

            # For lure_boar actions, mark the boar as discovered when ends
            if action.kind == "lure_boar" and action.target:
                target_boar_id = action.target
                if target_boar_id in state.resources:
                    node = state.resources[target_boar_id]
                    if node.type == "boar":
                        node.discovered = True
                        print(f"  Lure boar action ended, marking "
                              f"{target_boar_id} as discovered")

            # For build actions, complete the building work node
            # when action ends (complete immediately, not wait for next tick)
            if action.kind == "build" and action.target:
                print(f"Action ending: build at {state.time}, "
                      f"looking for work node: {action.target}")
                work_node = state.resources.get(action.target)
                if work_node and work_node.type == "building_work":
                    print("  Found building work node, completing it")
                    # Complete the building work node immediately
                    # This ensures buildings are created as soon as building
                    # completes, not waiting for the next tick
                    # Set remaining to 0 to ensure it completes
                    if work_node.remaining > 0:
                        work_node.remaining = 0
                    complete_building(state, work_node)
                elif not work_node:
                    print(f"WARNING: Building work node {action.target} "
                          f"not found for build action ending at "
                          f"{state.time}")
                    print(f"  Action start: {action.start}, "
                          f"end: {action.end}")
                    building_work_nodes = [
                        nid for nid, n in state.resources.items()
                        if n.type == 'building_work'
                    ]
                    print(f"  Available building work nodes: "
                          f"{building_work_nodes}")

            # Mark action as completed
            if action.action_id:
                state.completed_actions.add(action.action_id)

            # Mark action as executed in step (for non-produce, finite actions)
            # Infinite actions (gather, scout, etc.) should NOT be marked as
            # executed immediately because they can be interrupted by higher
            # priority actions. They will be marked as executed when they
            # actually end (e.g., when resource is depleted).
            if (action.step_id and action.action_id and
                    action.kind != "produce" and
                    action.end is not None):
                # Only mark finite actions as executed
                if unit.id in state.unit_steps:
                    step = next(
                        (s for s in state.unit_steps[unit.id]
                         if s["id"] == action.step_id),
                        None
                    )
                    if step:
                        if "executed_actions" not in step:
                            step["executed_actions"] = set()
                        step["executed_actions"].add(action.action_id)

            # For produce/build actions, immediately re-check the step to
            # queue the next action (allows continuous production/building)
            # BUT: For build actions, make sure the work node is completed
            # first
            # Also check for any abandoned building work nodes for this unit
            if action.kind == "build":
                # First, complete the current work node if it exists
                if action.target:
                    work_node = state.resources.get(action.target)
                    if work_node and work_node.type == "building_work":
                        if work_node.remaining > 0:
                            print(f"  Build action ended but work node still "
                                  f"has {work_node.remaining:.2f} remaining, "
                                  f"completing it")
                            work_node.remaining = 0
                            complete_building(state, work_node)

                # Also check for any other building work nodes for this unit
                # that might have been abandoned
                for node_id, node in list(state.resources.items()):
                    if (node.type == "building_work" and
                            unit.id in node.workers and
                            node.remaining > 0):
                        # This is an abandoned work node - complete it
                        print(f"  Found abandoned building work node "
                              f"{node_id} for {unit.id} with "
                              f"{node.remaining:.2f} remaining, completing it")
                        node.remaining = 0
                        complete_building(state, node)

            if action.kind in ("produce", "build") and action.step_id:
                if unit.id in state.unit_steps:
                    step = next(
                        (s for s in state.unit_steps[unit.id]
                         if s["id"] == action.step_id),
                        None
                    )
                    if step:
                        from aoe2_tools.services.sim.actions import (
                            select_action_from_step
                        )
                        from aoe2_tools.services.sim.io import (
                            _execute_action_from_step
                        )
                        # For build actions, make sure no work nodes are still
                        # being worked on before queuing a new action
                        if action.kind == "build":
                            # Check if there are any building work nodes for
                            # this unit that still have remaining work
                            for node_id, node in list(state.resources.items()):
                                if (node.type == "building_work" and
                                        unit.id in node.workers and
                                        node.remaining > 0):
                                    # Still working on a building - complete it
                                    # first before queuing new action
                                    print(f"  Unit {unit.id} still working on "
                                          f"building work node {node_id} "
                                          f"({node.remaining:.2f} remaining), "
                                          f"completing it before queuing new "
                                          f"action")
                                    node.remaining = 0
                                    complete_building(state, node)

                        # Re-check step immediately to queue next produce/build
                        # Note: select_action_from_step already selects by
                        # priority (actions are sorted by priority in
                        # parse_steps)
                        selected_action = select_action_from_step(step, state, unit_id=unit.id)
                        if selected_action:
                            # Start next action right after current one ends
                            _execute_action_from_step(
                                unit, selected_action, step, state, action.end
                            )
                            # If the selected action is infinite (gather,
                            # scout, etc.), the priority check in
                            # advance_timelines will handle switching to higher
                            # priority actions when they become available.
                            # Infinite actions are NOT marked as executed
                            # immediately, so they can be interrupted.

            # Track units with ended actions for step re-checking
            if action.step_id:
                units_with_ended_actions.append((unit.id, action.step_id))
            # Only increment index if we're not already at the end
            if unit.current_action_index < len(unit.actions) - 1:
                unit.current_action_index += 1

    # Check for step triggers after all timelines advanced
    _check_step_triggers(state, units_with_ended_actions)


def _check_priority_switch(state: GameState, unit, current_action):
    """
    Check if a higher priority action has become available for a unit
    with an infinite action (gather, scout, etc.).
    If so, end the current action and switch to the higher priority one.
    """
    if unit.id not in state.unit_steps:
        return

    # Only check "on_creation" steps for priority switching
    # Other steps are triggered by action completion
    for step in state.unit_steps[unit.id]:
        if step["trigger"] != "on_creation":
            continue

        # Get the priority of the current action
        current_priority = None
        if current_action.step_id == step["id"]:
            # Find the priority of the current action in the step
            for action_def in step["actions"]:
                if (action_def.get("id") ==
                        current_action.data.get("_instruction_id")):
                    current_priority = action_def.get("priority", 999)
                    break

        # If we couldn't find the priority, don't switch
        if current_priority is None:
            continue

        # Check if a higher priority action is available
        from aoe2_tools.services.sim.actions import select_action_from_step
        from aoe2_tools.services.sim.io import _execute_action_from_step

        # Check if a higher priority action is available
        selected_action = select_action_from_step(step, state, unit_id=unit.id)
        if selected_action:
            selected_priority = selected_action.get("priority", 999)
            selected_instruction_id = selected_action.get("id")
            current_instruction_id = current_action.data.get("_instruction_id")

            # Only switch if:
            # 1. Selected action has lower priority number (higher priority)
            # 2. It's a different action (different instruction ID)
            # 3. The current action hasn't already been ended
            # 4. We haven't already switched to this action (check if unit
            #    already has an action with this instruction_id starting at
            #    current time)
            if (selected_priority < current_priority and
                    selected_instruction_id != current_instruction_id and
                    current_action.end is None):
                # Check if we've already created this action in this tick
                already_switched = False
                for existing_action in unit.actions:
                    if (existing_action.data.get("_instruction_id") ==
                            selected_instruction_id and
                            existing_action.start == state.time):
                        already_switched = True
                        break

                if already_switched:
                    # Already switched to this action - just end current one
                    current_action.end = state.time
                    if current_action.action_id:
                        state.completed_actions.add(current_action.action_id)
                    break

                # End the current action and switch to higher priority one
                current_action.end = state.time
                # Mark current action as completed
                if current_action.action_id:
                    state.completed_actions.add(current_action.action_id)
                # Mark action as executed in step (for infinite actions that
                # end due to priority switch)
                if current_action.action_id:
                    if "executed_actions" not in step:
                        step["executed_actions"] = set()
                    step["executed_actions"].add(current_action.action_id)
                # Execute the higher priority action
                _execute_action_from_step(
                    unit, selected_action, step, state, state.time
                )
                # Only switch once per tick
                break


def _check_active_steps_for_unit(state: GameState, unit):
    """
    Check if unit should start a new action from an active step.
    Called when unit has no current action.
    """
    if unit.id not in state.unit_steps:
        return

    from aoe2_tools.services.sim.actions import select_action_from_step
    from aoe2_tools.services.sim.io import _execute_action_from_step

    # Check if unit already has actions scheduled in the future
    # If so, don't add new actions - wait for existing ones to start
    if unit.actions:
        # Check if there are any actions that haven't started yet
        for action in unit.actions:
            if action.start > state.time:
                # There's a future action - don't add new ones
                return
        # All actions have started - check if any are still active
        # (infinite actions or actions that haven't ended)
        # Also check if blank action just ended (end == state.time)
        for action in unit.actions:
            if action.start <= state.time:
                if action.end is None or action.end > state.time:
                    # There's an active action - don't add new ones
                    return
                # If blank action just ended (end == state.time),
                # we should still preserve it and start new actions after it
                if action.kind == "blank" and action.end == state.time:
                    # Blank action just ended - allow new actions to start
                    # but they should start after the blank action
                    pass

    # Check all steps for this unit
    for step in state.unit_steps[unit.id]:
        trigger = step["trigger"]

        # Check if step should be active
        is_active = False
        if trigger == "on_creation":
            # "on_creation" steps are always active (continuously check)
            # But only if we haven't already started actions from this step
            # Check if any existing action is from this step
            # (blank and build actions don't have step_id, so they don't count)
            has_action_from_step = False
            if unit.actions:
                for action in unit.actions:
                    # Skip blank and build actions - they don't count as step
                    # actions (build is part of building creation, not step logic)
                    if action.kind in ("blank", "build"):
                        continue
                    if action.step_id == step["id"]:
                        has_action_from_step = True
                        break
            # Only activate if we haven't started actions from this step yet
            # OR if the last action from this step has completed
            if not has_action_from_step:
                is_active = True
            elif unit.actions:
                # Check if the last action from this step has ended
                last_action_from_step = None
                for action in reversed(unit.actions):
                    # Skip blank and build actions when looking for step actions
                    if action.kind in ("blank", "build"):
                        continue
                    if action.step_id == step["id"]:
                        last_action_from_step = action
                        break
                if last_action_from_step:
                    if (last_action_from_step.end is not None and
                            last_action_from_step.end <= state.time):
                        # Last action from this step has ended
                        is_active = True
        elif trigger in state.completed_actions:
            # Action ID trigger - step becomes active when trigger completes
            # Check if we haven't already executed an action from this step
            # (simple heuristic: if last action isn't from this step)
            if not unit.actions:
                is_active = True
            else:
                last_action = unit.actions[-1]
                if last_action.step_id != step["id"]:
                    is_active = True

        if is_active:
            # Try to select an action from this step
            selected_action = select_action_from_step(step, state, unit_id=unit.id)
            if selected_action:
                # Determine start time
                current_time = state.time
                if unit.actions:
                    # Find the latest end time (including blank actions)
                    latest_end = None
                    for action in unit.actions:
                        if action.end is not None:
                            if latest_end is None or action.end > latest_end:
                                latest_end = action.end
                        else:
                            # Infinite action - use current time
                            latest_end = state.time
                    if latest_end is not None:
                        # Start new action after the latest action ends
                        # If blank action just ended, start immediately after
                        current_time = max(latest_end, state.time)

                _execute_action_from_step(
                    unit, selected_action, step, state, current_time
                )
                # Only execute one action per tick
                break
            else:
                # No action available from this step - add idle action
                # This happens when all actions in the step are unavailable
                # (e.g., build action target already exists, no resources,
                # sheep not discovered yet). Mark it with step_id so we can
                # re-check the step on subsequent ticks.
                from aoe2_tools.services.sim.actions import Action
                current_time = state.time
                if unit.actions:
                    # Find the latest end time
                    latest_end = None
                    for action in unit.actions:
                        if action.end is not None:
                            if latest_end is None or action.end > latest_end:
                                latest_end = action.end
                    if latest_end is not None:
                        current_time = max(latest_end, state.time)

                idle_action = Action(
                    kind="idle",
                    start=current_time,
                    # Infinite idle - will be removed when step re-checks
                    end=None,
                    target=None,
                    data={},
                    # Mark with step_id so we can re-check
                    step_id=step["id"],
                )
                unit.add_action(idle_action)
                # Only add idle once per tick
                break


def _check_step_triggers(
    state: GameState, units_with_ended_actions=None
):
    """Check for completed actions that trigger steps and execute them."""
    from aoe2_tools.services.sim.actions import (
        select_action_from_step
    )
    from aoe2_tools.services.sim.io import (
        _execute_action_from_step
    )

    if units_with_ended_actions is None:
        units_with_ended_actions = []

    # Re-check steps for units whose actions just ended
    for unit_id, step_id in units_with_ended_actions:
        if unit_id not in state.units or unit_id not in state.unit_steps:
            continue
        unit = state.units[unit_id]
        step = next(
            (s for s in state.unit_steps[unit_id] if s["id"] == step_id),
            None
        )
        if step:
            # Mark the completed action as executed (except produce actions)
            if unit.actions:
                last_action = unit.actions[-1]
                # Only mark as executed if it's not a produce action
                # (produce actions can be queued multiple times)
                if (last_action.action_id and
                        last_action.kind != "produce"):
                    # Initialize executed_actions set if not exists
                    if "executed_actions" not in step:
                        step["executed_actions"] = set()
                    step["executed_actions"].add(last_action.action_id)

                # For build actions, check if target building now exists
                # If it does, the build action is "done" and shouldn't retry
                if last_action.kind == "build" and last_action.data:
                    target = (
                        last_action.data.get("_target_building_id") or
                        last_action.target
                    )
                    if target and target in state.units:
                        # Building exists, mark this action as executed
                        if last_action.action_id:
                            if "executed_actions" not in step:
                                step["executed_actions"] = set()
                            step["executed_actions"].add(
                                last_action.action_id
                            )

                # For lure_boar actions, check if target boar is now discovered
                # If it is, the lure_boar action is "done" and shouldn't retry
                if (last_action.kind == "lure_boar" and
                        last_action.target):
                    target_boar_id = last_action.target
                    if target_boar_id in state.resources:
                        node = state.resources[target_boar_id]
                        if node.type == "boar" and node.discovered:
                            # Boar is discovered, mark this action as executed
                            # (already marked above, but ensure it's in set)
                            if last_action.action_id:
                                if "executed_actions" not in step:
                                    step["executed_actions"] = set()
                                step["executed_actions"].add(
                                    last_action.action_id
                                )

            # Re-check step for next available action
            # (will skip executed ones, but allow produce to queue)
            selected_action = select_action_from_step(step, state, unit_id=unit.id)
            if selected_action:
                current_time = state.time
                if unit.actions:
                    last_action = unit.actions[-1]
                    if last_action.end is not None:
                        current_time = last_action.end
                _execute_action_from_step(
                    unit, selected_action, step, state, current_time
                )

    # Check all units for steps that should trigger (action ID triggers)
    for unit_id, steps in state.unit_steps.items():
        if unit_id not in state.units:
            continue
        unit = state.units[unit_id]

        for step in steps:
            trigger = step["trigger"]

            # Check if step should trigger
            should_trigger = False
            if trigger == "on_creation":
                # Already handled in io.py, skip
                continue
            elif trigger in state.completed_actions:
                # Action ID trigger - check if step hasn't been executed
                # (simple check: if unit has no actions or last action
                # isn't from this step)
                should_trigger = True

            if should_trigger:
                # Select action from step based on priority
                selected_action = select_action_from_step(step, state, unit_id=unit.id)
                if selected_action:
                    # Find when to start the action
                    current_time = state.time
                    if unit.actions:
                        last_action = unit.actions[-1]
                        if last_action.end is not None:
                            current_time = last_action.end
                        else:
                            # Last action is infinite - use current time
                            current_time = state.time

                    _execute_action_from_step(
                        unit, selected_action, step, state, current_time
                    )


def simulate_tick(state: GameState):
    clear_all_workers(state)
    assign_units_to_nodes(state)
    perform_special_actions(state)
    apply_gather_and_decay(state)
    complete_zero_remaining_nodes(state)
    advance_timelines(state)
    state.record_resources()


def simulate(state: GameState, max_time: int):
    for t in range(0, max_time, TICK_SECONDS):
        state.time = t
        simulate_tick(state)
    return state
