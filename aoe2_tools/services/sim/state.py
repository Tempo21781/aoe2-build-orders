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
    RESOURCE_AMOUNTS,
)


@dataclass
class GameState:
    time: int = 0

    food: float = 200
    wood: float = 200
    gold: float = 100
    stone: float = 200

    age: str = "Dark"

    units: Dict[str, Unit] = field(default_factory=dict)
    resources: Dict[str, object] = field(default_factory=dict)
    pending_actions: Dict[str, List] = field(default_factory=dict)
    # Step-based action system
    action_ids: Dict[str, str] = field(
        default_factory=dict
    )  # action_id -> unit_id
    completed_actions: set = field(
        default_factory=set
    )  # Set of completed action IDs
    unit_steps: Dict[str, List] = field(
        default_factory=dict
    )  # unit_id -> list of steps
    next_action_id: int = 0  # Counter for unique action IDs
    # Resource counts from map (for lure limits)
    deer_count: int = 0  # Number of deer nodes from map
    boar_count: int = 0  # Number of boar nodes from map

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

    # Initialize resource nodes from map data
    if map_data and "resources" in map_data:
        _initialize_resources_from_map(state, map_data["resources"])
    else:
        # Fallback: create minimal default resource nodes if no map data
        # Use the same initialization logic with a default resources list
        default_resources = [
            {"name": "wood", "tiles": 20},
            {"name": "gold", "tiles": 1},
            {"name": "stone", "tiles": 1},
            {"name": "berries", "tiles": 1},
            {"name": "sheep", "tiles": 4},
            {"name": "deer", "tiles": 1},
            {"name": "boar", "tiles": 1},
        ]
        _initialize_resources_from_map(state, default_resources)

    state.record_resources()
    return state


def _initialize_resources_from_map(state: GameState, resources: List[dict]):
    """Initialize resource nodes from map data.

    Each resource entry in the map has:
    - name: resource type (wood, gold, stone, berries, sheep, deer, boar,
      forage)
    - tiles: number of tiles (each tile = one resource node)

    Note: Wood is aggregated into a single node for simplicity.
    """
    # Track how many of each resource type we've created
    resource_counters = {}
    # Aggregate wood tiles into a single node
    total_wood_tiles = 0

    for resource_entry in resources:
        resource_name = resource_entry.get("name", "").lower()
        tiles = resource_entry.get("tiles", 0)

        # Map resource names to node types and amounts
        if resource_name == "wood":
            # Aggregate all wood tiles into a single node
            total_wood_tiles += tiles
            continue
        elif resource_name == "gold":
            resource_type = "gold"
            amount_per_tile = RESOURCE_AMOUNTS["Gold"]["gold"]
            discovered = True
        elif resource_name == "stone":
            resource_type = "stone"
            amount_per_tile = RESOURCE_AMOUNTS["Stone"]["stone"]
            discovered = True
        elif resource_name in ["berries", "forage"]:
            resource_type = "berries"
            amount_per_tile = RESOURCE_AMOUNTS["Berries"]["food"]
            discovered = True
        elif resource_name == "sheep":
            resource_type = "sheep"
            amount_per_tile = RESOURCE_AMOUNTS["Sheep"]["food"]
            discovered = False  # Sheep start undiscovered
        elif resource_name == "deer":
            resource_type = "hunt"
            amount_per_tile = RESOURCE_AMOUNTS["Deer"]["food"]
            discovered = False  # Deer start undiscovered
            # Track deer count for lure limits
            state.deer_count += tiles
        elif resource_name == "boar":
            resource_type = "boar"
            amount_per_tile = RESOURCE_AMOUNTS["Boar"]["food"]
            discovered = False  # Boar start undiscovered
            # Track boar count for lure limits
            state.boar_count += tiles
        else:
            continue  # Skip unknown resource types

        # Create one node per tile (except wood, which is aggregated)
        if resource_type not in resource_counters:
            resource_counters[resource_type] = 0

        for tile_idx in range(tiles):
            resource_counters[resource_type] += 1
            node_id = f"{resource_type}-{resource_counters[resource_type]}"

            if resource_type == "gold":
                node = create_gold_node(node_id, amount_per_tile)
            elif resource_type == "stone":
                node = create_stone_node(node_id, amount_per_tile)
            elif resource_type == "berries":
                node = create_berries_node(node_id, amount_per_tile)
            elif resource_type == "sheep":
                node = create_sheep_node(node_id, discovered=discovered)
            elif resource_type == "hunt":
                node = create_deer_node(node_id, discovered=discovered)
            elif resource_type == "boar":
                node = create_boar_node(node_id, discovered=discovered)
            else:
                continue

            state.add_resource_node(node)

    # Create a single aggregated wood node if there are any wood tiles
    if total_wood_tiles > 0:
        wood_amount_per_tile = RESOURCE_AMOUNTS["Wood"]["wood"]
        total_wood_amount = total_wood_tiles * wood_amount_per_tile
        wood_node = create_wood_node("wood-1", total_wood_amount)
        state.add_resource_node(wood_node)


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
    if overrides.get("villagers") is not None:
        count = overrides["villagers"]
        # Remove existing villagers
        to_remove = [
            uid for uid, u in state.units.items() if u.type == "villager"
        ]
        for uid in to_remove:
            del state.units[uid]
        # Add new villagers
        for i in range(1, count + 1):
            v = Villager(id=f"vil-{i}")
            state.add_unit(v)
    if overrides.get("scout") is not None:
        if overrides["scout"]:
            if "scout-1" not in state.units:
                scout = Scout(id="scout-1")
                state.add_unit(scout)
        else:
            if "scout-1" in state.units:
                del state.units["scout-1"]
    if overrides.get("tc") is not None:
        if overrides["tc"]:
            if "tc-1" not in state.units:
                tc = Building(id="tc-1", building_type="tc")
                state.add_unit(tc)
        else:
            if "tc-1" in state.units:
                del state.units["tc-1"]

    return state
