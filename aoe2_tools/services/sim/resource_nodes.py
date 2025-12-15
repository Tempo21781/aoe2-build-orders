# aoe2_tools/services/sim/resource_nodes.py

from dataclasses import dataclass, field
from typing import Set
from aoe2_tools.services.sim.constants import (
    GATHER_RATES,
    FOOD_DECAY_RATES,
    RESOURCE_AMOUNTS,
    BUILDINGS,
    UNITS,
    TECHS,
)


@dataclass
class ResourceNode:
    id: str
    type: str                  # "wood", "gold", "sheep", "hunt", "boar"...
    subtype: str = ""          # "produce" or "research" (only for type="work")
    item: str = ""             # unit or tech name (work nodes)
    remaining: float = 0.0
    rate_per_unit: float = 1.0
    decay_per_second: float = 0.0
    workers: Set[str] = field(default_factory=set)
    discovered: bool = True

    def add_worker(self, unit_id: str):
        self.workers.add(unit_id)

    def remove_worker(self, unit_id: str):
        self.workers.discard(unit_id)

    def total_work_rate(self):
        vils = len(self.workers)
        if vils == 0:
            return 0.0

        if self.type == "building_work":
            return (vils + 2) / 3.0

        return self.rate_per_unit * vils


# -----------------------------
# Gatherables
# -----------------------------

def create_wood_node(id: str, amount: float) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="wood",
        remaining=amount,
        rate_per_unit=GATHER_RATES["Wood"],
    )


def create_gold_node(id: str, amount: float) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="gold",
        remaining=amount,
        rate_per_unit=GATHER_RATES["Gold"],
    )


def create_stone_node(id: str, amount: float) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="stone",
        remaining=amount,
        rate_per_unit=GATHER_RATES["Stone"],
    )


def create_berries_node(id: str, amount: float) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="berries",
        remaining=amount,
        rate_per_unit=GATHER_RATES["Berries"],
    )


def create_farm_node(id: str) -> ResourceNode:
    """Create a farm resource node that can be gathered from."""
    return ResourceNode(
        id=id,
        type="farm",
        remaining=RESOURCE_AMOUNTS["Farm"]["food"],
        rate_per_unit=GATHER_RATES["Farm"],
        decay_per_second=0.0,  # Farms don't decay
        discovered=True,
    )


# -----------------------------
# Decaying Food Pools
# -----------------------------

def create_sheep_node(id: str, discovered: bool = False) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="sheep",
        remaining=RESOURCE_AMOUNTS["Sheep"]["food"],
        rate_per_unit=GATHER_RATES["Sheep"],
        decay_per_second=FOOD_DECAY_RATES["Sheep"],
        discovered=discovered,
    )


def create_deer_node(id: str, discovered: bool = False) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="hunt",
        remaining=RESOURCE_AMOUNTS["Deer"]["food"],
        rate_per_unit=GATHER_RATES["Hunt"],
        decay_per_second=FOOD_DECAY_RATES["Hunt"],
        discovered=discovered,
    )


def create_boar_node(id: str, discovered: bool = False) -> ResourceNode:
    return ResourceNode(
        id=id,
        type="boar",
        remaining=RESOURCE_AMOUNTS["Boar"]["food"],
        rate_per_unit=GATHER_RATES["Hunt"],
        decay_per_second=FOOD_DECAY_RATES["Boar"],
        discovered=discovered,
    )


# -----------------------------
# Building Work
# -----------------------------

def create_build_work_node(id: str, building_type: str) -> ResourceNode:
    data = BUILDINGS.get(building_type)
    if not data:
        raise ValueError(f"Unknown building type: {building_type}")

    work_amount = data["work"]

    return ResourceNode(
        id=id,
        type="building_work",
        subtype="",
        item=building_type,
        remaining=work_amount,
        rate_per_unit=1.0,
    )


# -----------------------------
# Unified Work Nodes (produce and research)
# -----------------------------

def create_work_node(id: str, subtype: str, item: str) -> ResourceNode:
    if subtype == "produce":
        data = UNITS.get(item)
        if not data:
            raise ValueError(f"Unknown unit type: {item}")
        remaining = data["time"]

    elif subtype == "research":
        data = TECHS.get(item)
        if not data:
            raise ValueError(f"Unknown tech: {item}")
        remaining = data["time"]

    else:
        raise ValueError(f"Invalid work subtype: {subtype}")

    return ResourceNode(
        id=id,
        type="work",
        subtype=subtype,
        item=item,
        remaining=remaining,
        rate_per_unit=1.0,
    )
