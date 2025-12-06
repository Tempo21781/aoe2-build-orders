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
    LURE_DURATION,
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
    for node in state.resources.values():
        if node.remaining <= 0:
            continue

        decay = node.decay_per_second * TICK_SECONDS
        gather = node.total_work_rate() * TICK_SECONDS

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


def complete_building(state: GameState, node: ResourceNode):
    building_type = node.item
    count = len([u for u in state.units.values() if u.type == building_type])
    new_id = f"{building_type}-{count + 1}"
    b = Building(id=new_id, building_type=building_type)
    state.add_unit(b)
    del state.resources[node.id]


def complete_work(state: GameState, node: ResourceNode):
    if node.subtype == "produce":
        unit_type = node.item
        count = len([u for u in state.units.values() if u.type == unit_type])
        new_id = f"{unit_type}-{count + 1}"
        if unit_type == "Villager":
            new_unit = Villager(id=new_id)
        else:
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
                },
            )
        state.add_unit(new_unit)
        del state.resources[node.id]

    elif node.subtype == "research":
        tech = node.item
        if tech == "Feudal":
            state.age = "Feudal"
        elif tech == "Castle":
            state.age = "Castle"
        del state.resources[node.id]


def complete_zero_remaining_nodes(state: GameState):
    completed = []
    for node in state.resources.values():
        if node.remaining <= 0:
            completed.append(node.id)

    for nid in completed:
        node = state.resources[nid]
        if node.type == "building_work":
            complete_building(state, node)
        elif node.type == "work":
            complete_work(state, node)
        else:
            del state.resources[nid]


def _apply_lure_deer(state: GameState, unit, action):
    if action.data.get("_lure_done"):
        return

    dur = LURE_DURATION["Deer"]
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

    dur = LURE_DURATION["Boar"]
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

    if not _can_afford(state, cost):
        return

    _apply_cost(state, cost)

    work_id = f"work-{unit.id}-{state.time}"
    wn = create_work_node(
        id=work_id,
        subtype="produce",
        item=unit_type,
    )
    wn.add_worker(unit.id)
    state.add_resource_node(wn)
    action.data["_work_created"] = True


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
    action.data["_work_created"] = True


def _apply_build(state: GameState, unit, action):
    if action.data.get("_work_created"):
        return
    btype = action.data.get("building_type")
    if not btype:
        return

    data = BUILDINGS.get(btype)
    if not data:
        return
    cost = data.get("cost", {})

    if not _can_afford(state, cost):
        return

    _apply_cost(state, cost)

    work_id = f"build-{btype}-{state.time}"
    node = create_build_work_node(work_id, btype)
    node.item = btype
    node.add_worker(unit.id)
    state.add_resource_node(node)
    action.data["_work_created"] = True


def perform_special_actions(state: GameState):
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if not action:
            continue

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
    for unit in state.units.values():
        action = unit.current_action(state.time)
        if action is None:
            continue
        if action.end is not None and state.time >= action.end:
            unit.current_action_index += 1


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
