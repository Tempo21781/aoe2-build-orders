# aoe2_tools/services/sim/state.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from aoe2_tools.services.sim.units import Villager, Scout, Building, Unit
from aoe2_tools.services.sim.resource_nodes import (
    create_wood_node,
    create_gold_node,
    create_stone_node,
    create_berries_node,
    create_sheep_node,
    create_deer_node,
    create_boar_node,
)
from aoe2_tools.services.sim.constants import (
    DEFAULT_STARTING_RESOURCES,
    MAX_SHEEP_FROM_MAP,
)


@dataclass
class GameState:
    time: int = 0

    food: float = DEFAULT_STARTING_RESOURCES["food"]
    wood: float = DEFAULT_STARTING_RESOURCES["wood"]
    gold: float = DEFAULT_STARTING_RESOURCES["gold"]
    stone: float = DEFAULT_STARTING_RESOURCES["stone"]

    age: str = "Dark"

    units: Dict[str, Unit] = field(default_factory=dict)
    resources: Dict[str, object] = field(default_factory=dict)
    pending_actions: Dict[str, List] = field(default_factory=dict)
    # Step-based action system
    action_ids: Dict[str, str] = field(default_factory=dict)  # action_id -> unit_id
    completed_actions: set = field(default_factory=set)  # Set of completed action IDs
    unit_steps: Dict[str, List] = field(default_factory=dict)  # unit_id -> list of steps

    time_series: List[int] = field(default_factory=list)
    food_series: List[float] = field(default_factory=list)
    wood_series: List[float] = field(default_factory=list)
    gold_series: List[float] = field(default_factory=list)
    stone_series: List[float] = field(default_factory=list)

    def add_unit(self, unit: Unit):
        self.units[unit.id] = unit

    def add_resource_node(self, node):
        self.resources[node.id] = node

    def record_resources(self):
        self.time_series.append(self.time)
        self.food_series.append(self.food)
        self.wood_series.append(self.wood)
        self.gold_series.append(self.gold)
        self.stone_series.append(self.stone)


# -----------------------------
# Initialization
# -----------------------------

def create_default_state(map_data: Optional[dict] = None) -> GameState:
    state = GameState()

    for i in range(1, 4):
        v = Villager(id=f"vil-{i}")
        state.add_unit(v)

    scout = Scout(id="scout-1")
    state.add_unit(scout)

    tc = Building(id="tc-1", building_type="tc")
    state.add_unit(tc)

    for i in range(1, MAX_SHEEP_FROM_MAP + 1):
        sheep = create_sheep_node(id=f"sheep-{i}")
        state.add_resource_node(sheep)

    deer = create_deer_node(id="deer-1")
    deer.remaining = 0
    deer.discovered = False
    state.add_resource_node(deer)

    boar = create_boar_node(id="boar-1")
    boar.remaining = 0
    boar.discovered = False
    state.add_resource_node(boar)

    if map_data:
        w = map_data.get("wood", 2000)
        g = map_data.get("gold", 800)
        s = map_data.get("stone", 500)
        b = map_data.get("berries", 250)

        state.add_resource_node(create_wood_node("wood-1", w))
        state.add_resource_node(create_gold_node("gold-1", g))
        state.add_resource_node(create_stone_node("stone-1", s))
        state.add_resource_node(create_berries_node("berries-1", b))

    state.record_resources()
    return state


# -----------------------------
# Starting State Overrides
# -----------------------------

def apply_starting_overrides(state: GameState, overrides: dict):
    if overrides.get("food") is not None:
        state.food = overrides["food"]
    if overrides.get("wood") is not None:
        state.wood = overrides["wood"]
    if overrides.get("gold") is not None:
        state.gold = overrides["gold"]
    if overrides.get("stone") is not None:
        state.stone = overrides["stone"]

    vill_target = overrides.get("villagers")
    if vill_target is not None:
        current = len(
            [u for u in state.units.values() if u.type == "villager"])
        if vill_target > current:
            for i in range(current + 1, vill_target + 1):
                v = Villager(id=f"vil-{i}")
                state.add_unit(v)
        elif vill_target < current:
            for uid in list(state.units.keys()):
                if state.units[uid].type == "villager" and int(
                        uid.split("-")[1]) > vill_target:
                    del state.units[uid]

    if overrides.get("scout") is False:
        if "scout-1" in state.units:
            del state.units["scout-1"]
    elif overrides.get("scout") is True:
        if "scout-1" not in state.units:
            state.add_unit(Scout(id="scout-1"))

    if overrides.get("tc") is False:
        if "tc-1" in state.units:
            del state.units["tc-1"]
    elif overrides.get("tc") is True:
        if "tc-1" not in state.units:
            state.add_unit(Building(id="tc-1", building_type="tc"))

    state.time_series = []
    state.food_series = []
    state.wood_series = []
    state.gold_series = []
    state.stone_series = []
    state.record_resources()

    return state
