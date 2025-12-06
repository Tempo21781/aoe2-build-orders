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
    FOOD_AMOUNTS,
    LURE,
    MAX_DEER_FROM_LURE,
    MAX_BOAR_FROM_LURE,
    BUILDINGS,
    UNITS,
    TECHS,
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
    return True


def _apply_cost(state: GameState, cost: dict):
    if not cost:
        return
    state.food -= cost.get("food", 0)
    state.wood -= cost.get("wood", 0)
    state.gold -= cost.get("gold", 0)
    state.stone -= cost.get("stone", 0)


def assign_units_to_nodes(state: GameState):
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if not action or not action.target:
            continue
        node = state.resources.get(action.target)
        if not node:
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

        decay = node.decay_per_second * TICK_SECONDS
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
            if node.remaining % FOOD_AMOUNTS["Sheep"] != 0:
                node.remaining -= (decay + gather)
            else:
                node.remaining -= gather
        else:
            node.remaining -= (gather + decay)

        if node.remaining < 0:
            gather += node.remaining
            node.remaining = 0

        if node.type in ("sheep", "hunt", "boar", "berries"):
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
        pass
    else:
        # Create new building
        if target_id:
            # Use specified target ID
            new_id = target_id
            print(f"  Using specified target ID: {new_id}")
        else:
            # Generate ID based on count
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
            state.add_unit(b)
            print(f"  Building {new_id} added to state")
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
                    selected_action = select_action_from_step(step, state)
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


def handle_depleted_sheep(state: GameState, node: ResourceNode):
    """When a sheep node is depleted, transition villagers to next sheep."""
    if node.type != "sheep" or node.remaining > 0:
        return

    # Find villagers currently gathering from this node
    # Check their current actions since workers are cleared each tick
    villagers_to_transition = []
    for unit in state.units.values():
        if unit.type != "villager":
            continue
        action = unit.current_action(state.time)
        if action and action.kind == "gather" and action.target == node.id:
            villagers_to_transition.append(unit)

    if not villagers_to_transition:
        return

    # Find next available sheep node
    sheep_nodes = [
        n for n in state.resources.values()
        if n.type == "sheep" and n.remaining > 0 and n.id != node.id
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
                selected_action = select_action_from_step(step, state)
                if selected_action:
                    # Execute the next action
                    _execute_action_from_step(
                        unit, selected_action, step, state, state.time + 1
                    )
                    continue  # Skip old behavior

        # Old behavior: transition to next sheep (backward compatibility)
        if sheep_nodes:
            # Sort by ID to get consistent ordering (sheep-1, sheep-2, etc.)
            sheep_nodes.sort(key=lambda n: n.id)
            next_sheep = sheep_nodes[0]

            # Add idle action for 1 second, then gather
            idle_action = Action(
                kind="idle",
                start=state.time,
                end=state.time + 1,
                target=None,
                data={},
            )
            unit.add_action(idle_action)

            # Add new gather action for next sheep
            gather_action = Action(
                kind="gather",
                start=state.time + 1,
                end=None,
                target=next_sheep.id,
                data={"resource": "sheep"},
            )
            unit.add_action(gather_action)
        else:
            # No more sheep available - idle indefinitely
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
        elif node.type == "sheep":
            # Handle sheep depletion before deleting
            handle_depleted_sheep(state, node)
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
    max_food = MAX_DEER_FROM_LURE * FOOD_AMOUNTS["Deer"]
    node.remaining = min(node.remaining + FOOD_AMOUNTS["Deer"], max_food)
    node.discovered = True
    action.data["_lure_done"] = True


def _apply_lure_boar(state: GameState, unit, action):
    if action.data.get("_lure_done"):
        return

    dur = LURE["Boar"]["work"]
    if state.time < action.start + dur:
        return

    boar_nodes = [n for n in state.resources.values() if n.type == "boar"]
    if not boar_nodes:
        return

    node = boar_nodes[0]
    max_food = MAX_BOAR_FROM_LURE * FOOD_AMOUNTS["Boar"]
    node.remaining = min(node.remaining + FOOD_AMOUNTS["Boar"], max_food)
    node.discovered = True
    action.data["_lure_done"] = True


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

    # If cost was already paid during action selection, skip cost deduction
    if not action.data.get("_cost_paid"):
        if not _can_afford(state, cost):
            return
        _apply_cost(state, cost)

    # Store original target building ID before overwriting
    original_target = action.target
    if original_target:
        action.data["_target_building_id"] = original_target

    # Generate unique work_id using unit ID to avoid conflicts
    # when multiple units build same building type at same time
    work_id = f"build-{btype}-{unit.id}-{state.time}"
    print(f"Creating building work node: {work_id} for {unit.id} "
          f"building {btype}, target: {original_target}")
    node = create_build_work_node(work_id, btype)
    node.item = btype
    # Store target building ID in work node for completion
    if original_target:
        node.subtype = original_target  # Reuse subtype field for target ID
        print(f"  Stored target ID in subtype: {original_target}")
    node.add_worker(unit.id)
    state.add_resource_node(node)
    # Set target to work_id for assignment logic
    # Original target is stored in action.data["_target_building_id"]
    action.target = work_id
    action.data["_work_created"] = True
    print(f"  Building work node created, remaining: {node.remaining}")


def perform_special_actions(state: GameState):
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if not action:
            continue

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
                    selected_action = select_action_from_step(step, state)
                    if selected_action:
                        _execute_action_from_step(
                            unit, selected_action, step, state, state.time
                        )
                    continue  # Skip applying this build action

        if action.kind == "lure_deer":
            _apply_lure_deer(state, unit, action)
        elif action.kind == "lure_boar":
            _apply_lure_boar(state, unit, action)
        elif action.kind == "produce":
            _apply_produce(state, unit, action)
        elif action.kind == "research":
            _apply_research(state, unit, action)
        elif action.kind == "build":
            _apply_build(state, unit, action)


def advance_timelines(state: GameState):
    units_with_ended_actions = []
    for unit in state.units.values():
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

            if not has_future_actions:
                # No future actions and no current action - check steps
                _check_active_steps_for_unit(state, unit)
            continue
        if action.end is not None and state.time >= action.end:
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
                        selected_action = select_action_from_step(step, state)
                        if selected_action:
                            # Start next action right after current one ends
                            _execute_action_from_step(
                                unit, selected_action, step, state, action.end
                            )

            # Track units with ended actions for step re-checking
            if action.step_id:
                units_with_ended_actions.append((unit.id, action.step_id))
            # Only increment index if we're not already at the end
            if unit.current_action_index < len(unit.actions) - 1:
                unit.current_action_index += 1

    # Check for step triggers after all timelines advanced
    _check_step_triggers(state, units_with_ended_actions)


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
            # (blank actions don't have step_id, so they don't count)
            has_action_from_step = False
            if unit.actions:
                for action in unit.actions:
                    # Skip blank actions - they don't count as step actions
                    if action.kind == "blank":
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
                    # Skip blank actions when looking for step actions
                    if action.kind == "blank":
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
            selected_action = select_action_from_step(step, state)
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

            # Re-check step for next available action
            # (will skip executed ones, but allow produce to queue)
            selected_action = select_action_from_step(step, state)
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
                selected_action = select_action_from_step(step, state)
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
