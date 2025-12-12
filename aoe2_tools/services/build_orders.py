# aoe2_tools/services/build_orders.py

from pathlib import Path
from typing import Dict, List, Any, Optional
import json
from aoe2_tools.services.sim.io import (
    run_simulation_from_payload,
    serialize_simulation_result,
)
from aoe2_tools.services.sim.constants import (
    BUILDINGS,
    UNITS,
    TECHS,
    LURE,
    GATHER_RATES,
)


class BuildOrderService:
    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / "data"
        self.build_orders_file = self.data_dir / "build_orders.json"

    def get_all_build_orders(self):
        try:
            with open(self.build_orders_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def get_build_order(self, bo_id):
        for bo in self.get_all_build_orders():
            if bo.get("id") == bo_id:
                return bo
        return None

    def save_build_order(self, bo):
        data = self.get_all_build_orders()
        data.append(bo)
        with open(self.build_orders_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def simulate_build_order(payload):
    state = run_simulation_from_payload(payload)
    return serialize_simulation_result(state)


def check_building_prerequisites(
    prerequisite: Optional[Dict[str, Any]],
    built_units: List[Dict[str, Any]],
    researched_techs: List[str]
) -> bool:
    """
    Check if building prerequisites are met.

    Args:
        prerequisite: Prerequisite dict with "buildings" and "techs" keys
        built_units: List of unit dicts with "type" key (e.g., [{"type": "Barracks"}])
        researched_techs: List of tech names that have been researched

    Returns:
        True if prerequisites are met, False otherwise
    """
    if prerequisite is None:
        return True

    # Check building prerequisites
    buildings_req = prerequisite.get("buildings")
    if buildings_req is not None:
        if isinstance(buildings_req, dict) and "count" in buildings_req:
            # New format: count unique buildings from set
            required_count = buildings_req["count"]
            allowed_set = set(buildings_req["from"])
            # Extract building types from built units
            built_types = {
                unit["type"] for unit in built_units
                if unit.get("type") in allowed_set
            }
            if len(built_types) < required_count:
                return False
        elif isinstance(buildings_req, list):
            # Old format: list of required buildings
            for req_building in buildings_req:
                if req_building is not None:
                    if not any(
                        unit.get("type") == req_building
                        for unit in built_units
                    ):
                        return False

    # Check tech prerequisites
    techs_req = prerequisite.get("techs")
    if techs_req is not None:
        for req_tech in techs_req:
            if req_tech not in researched_techs:
                return False

    return True


def get_available_actions(
    unit_type: str,
    built_units: List[Dict[str, Any]],
    researched_techs: List[str]
) -> List[Dict[str, Any]]:
    """
    Get available actions for a given unit type based on prerequisites.

    Args:
        unit_type: Type of unit (e.g., "villager", "scout", "tc", "Barracks")
        built_units: List of unit dicts with "type" key
        researched_techs: List of tech names that have been researched

    Returns:
        List of available action dicts with "kind", "params", "label", etc.
    """
    available = []

    # Normalize unit type (frontend uses lowercase, constants use TitleCase)
    unit_type_normalized = unit_type.lower()

    # Check if it's a building type (case-insensitive match)
    building_type = None
    for building_name in BUILDINGS.keys():
        if building_name.lower() == unit_type_normalized:
            building_type = building_name
            break

    # Handle special cases for unit types
    if unit_type_normalized == "villager":
        # Gather actions (always available)
        # Map lowercase resource names to GATHER_RATES keys (which are capitalized)
        resource_map = {
            "sheep": "Sheep",
            "hunt": "Hunt",
            "berries": "Berries",
            "wood": "Wood",
            "gold": "Gold",
            "stone": "Stone",
        }

        # Build actions (check prerequisites)
        for building_name, building_data in BUILDINGS.items():
            if building_data.get("worker") == "Villager":
                prereq = building_data.get("prerequisite")
                if check_building_prerequisites(prereq, built_units, researched_techs):
                    if building_name == "Farm":
                        resource_map["farm"] = "Farm"
                    else:
                        available.append({
                            "kind": "build",
                            "params": {"building_type": building_name},
                            "label": f"Build {building_name}",
                            "cost": building_data.get("cost", {}),
                            "duration": building_data.get("work"),
                        })

        for resource_key, resource_name in resource_map.items():
            if resource_name in GATHER_RATES:
                available.append({
                    "kind": "gather",
                    "params": {"resource": resource_key},  # Use lowercase for params
                    "label": f"Gather {resource_name}",
                })

        # Lure boar (villager can lure boar)
        if "Boar" in LURE and LURE["Boar"].get("worker") == "Villager":
            available.append({
                "kind": "lure_boar",
                "params": {},
                "label": "Lure Boar",
            })

    elif unit_type_normalized == "scout":
        # Lure deer (scout can lure deer)
        if "Deer" in LURE and LURE["Deer"].get("worker") == "Scout":
            available.append({
                "kind": "lure_deer",
                "params": {},
                "label": "Lure Deer",
            })

        # Basic actions
        available.append({
            "kind": "scout",
            "params": {},
            "label": "Scout"
        })

    elif unit_type_normalized in ["tc", "towncenter"]:
        # Town Center produce/research actions (tc is not in BUILDINGS, it's special)
        # Produce actions (check prerequisites)
        for unit_name, unit_data in UNITS.items():
            if unit_data.get("worker") == "TownCenter":
                prereq = unit_data.get("prerequisite")
                if check_building_prerequisites(prereq, built_units, researched_techs):
                    available.append({
                        "kind": "produce",
                        "params": {"unit_type": unit_name},
                        "label": f"Produce {unit_name}",
                        "cost": unit_data.get("cost", {}),
                        "duration": unit_data.get("time"),
                    })

        # Research actions (check prerequisites)
        for tech_name, tech_data in TECHS.items():
            if tech_data.get("worker") == "TownCenter":
                prereq = tech_data.get("prerequisite")
                if check_building_prerequisites(prereq, built_units, researched_techs):
                    available.append({
                        "kind": "research",
                        "params": {"tech": tech_name},
                        "label": f"Research {tech_name}",
                        "cost": tech_data.get("cost", {}),
                        "duration": tech_data.get("time"),
                    })

    elif building_type:
        # It's a building that can produce/research
        building_data = BUILDINGS[building_type]
        building_worker = building_data.get("worker")
        if building_worker:
                # Produce actions from this building
                for unit_name, unit_data in UNITS.items():
                    if unit_data.get("worker") == building_worker:
                        prereq = unit_data.get("prerequisite")
                        if check_building_prerequisites(prereq, built_units, researched_techs):
                            available.append({
                                "kind": "produce",
                                "params": {"unit_type": unit_name},
                                "label": f"Produce {unit_name}",
                                "cost": unit_data.get("cost", {}),
                                "duration": unit_data.get("time"),
                            })

                # Research actions from this building
                for tech_name, tech_data in TECHS.items():
                    if tech_data.get("worker") == building_worker:
                        prereq = tech_data.get("prerequisite")
                        if check_building_prerequisites(prereq, built_units, researched_techs):
                            available.append({
                                "kind": "research",
                                "params": {"tech": tech_name},
                                "label": f"Research {tech_name}",
                                "cost": tech_data.get("cost", {}),
                                "duration": tech_data.get("time"),
                            })

    return available
