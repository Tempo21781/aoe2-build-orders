# aoe2_tools/services/sim/io.py

from typing import Dict, Any
from aoe2_tools.services.sim.state import (
    create_default_state,
    apply_starting_overrides,
    GameState,
)
from aoe2_tools.services.sim.actions import parse_actions
from aoe2_tools.services.sim.units import Unit, Villager, Scout, Building
from aoe2_tools.services.sim.engine import simulate


def run_simulation_from_payload(payload: Dict[str, Any]) -> GameState:
    map_data = payload.get("map_data", None)
    starting_state = payload.get("starting_state", {})
    raw_units = payload.get("units", {})
    raw_resources = payload.get("resources", {})
    raw_actions = payload.get("actions", {})
    max_time = int(payload.get("max_time", 900))

    state = create_default_state(map_data)
    state = apply_starting_overrides(state, starting_state)

    for uid, udata in raw_units.items():
        utype = udata.get("type")
        if utype == "villager":
            u = Villager(id=uid)
        elif utype == "scout":
            u = Scout(id=uid)
        elif utype == "tc":
            u = Building(id=uid, building_type="tc")
        else:
            u = Building(id=uid, building_type=utype)
        state.add_unit(u)

    for uid, actions_raw in raw_actions.items():
        if uid not in state.units:
            continue
        unit = state.units[uid]
        actions = parse_actions(actions_raw)
        for a in actions:
            unit.add_action(a)

    return simulate(state, max_time=max_time)


def serialize_simulation_result(state: GameState) -> Dict[str, Any]:
    out_units = {}
    for uid, u in state.units.items():
        timeline = []
        for a in u.actions:
            timeline.append(
                {
                    "kind": a.kind,
                    "start": a.start,
                    "end": a.end,
                    "target": a.target,
                    "data": a.data,
                }
            )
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
        },
        "age": state.age,
        "units": out_units,
        "resource_nodes": out_resources,
    }
