"""
Build order routes
"""
import json
from pathlib import Path
from flask import Blueprint, render_template, jsonify, request
from aoe2_tools.services.build_orders import (
    BuildOrderService,
    simulate_build_order,
    get_available_actions,
)
from aoe2_tools.services.data_loader import (
    get_civs, get_available_maps, get_map_data,
)

build_orders_bp = Blueprint(
    "build_orders", __name__, url_prefix="/tools/build-orders"
)


@build_orders_bp.route("/")
def list_build_orders():
    civs = get_civs() or []
    maps = get_available_maps()

    # Load pre-loaded build orders
    build_orders = []
    build_orders_dir = (
        Path(__file__).parent.parent / "pre_loaded_build_orders"
    )
    if build_orders_dir.exists():
        for json_file in build_orders_dir.glob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    build_orders.append({
                        "id": json_file.stem,
                        "name": data.get("name", json_file.stem),
                    })
            except Exception:
                # Skip invalid files
                continue
        # Sort by name
        build_orders.sort(key=lambda x: x["name"])

    return render_template(
        "tools/build_orders.html",
        civs=civs,
        maps=maps,
        build_orders=build_orders
    )


build_order_service = BuildOrderService()


@build_orders_bp.route("/api/list")
def api_list():
    build_orders = build_order_service.get_all_build_orders()
    return jsonify(build_orders)


@build_orders_bp.route("/api/<int:build_order_id>")
def api_get(build_order_id):
    build_order = build_order_service.get_build_order(build_order_id)
    if build_order:
        return jsonify(build_order)
    return jsonify({"error": "Build order not found"}), 404


@build_orders_bp.route("/api/map/<map_name>")
def api_map(map_name):
    map_data = get_map_data(map_name)
    if map_data:
        return jsonify(map_data)
    return jsonify({"error": "Map not found"}), 404


@build_orders_bp.route("/simulate", methods=["POST"])
def simulate_build_orders_route():
    """
    Run the AoE2-style build simulation using the world-task architecture.

    =====================================================================
    REQUEST FORMAT
    =====================================================================

    JSON Body:
    {
        "starting_state": { ... optional ... },
        "map_data": { ... optional ... },
        "units": { ... required ... },
        "actions": { ... optional ... },
        "max_time": 600
    }

    ---------------------------------------------------------------------
    1. starting_state (optional)
    ---------------------------------------------------------------------
    Describes initial player resources and starting units.

    {
        "food":    int,
        "wood":    int,
        "gold":    int,
        "stone":   int,
        "villagers": int,
        "scout":   bool,
        "tc":      bool
    }

    Notes:
    - Any missing resources fall back to game defaults.
    - If "villagers" is provided, that many idle villagers are created.
    - If "scout" is true, a scout unit is added.
    - If "tc" is true, a town center building is added.

    ---------------------------------------------------------------------
    2. map_data (optional)
    ---------------------------------------------------------------------
    Defines initial resource pools.

    {
        "wood":    int,
        "gold":    int,
        "stone":   int,
        "berries": int,
        "sheep":   4   # optional, creates this many sheep nodes
    }

    Notes:
    - Omitted values fall back to map defaults from your internal rules.
    - Sheep, hunt, boar are created with 0 remaining food until discovered
      by luring or scouting actions.

    ---------------------------------------------------------------------
    3. units (required)
    ---------------------------------------------------------------------
    Declares all units and buildings present at the start of the simulation.

    Example:
    {
        "vil-1":  { "type": "villager"  },
        "vil-2":  { "type": "villager"  },
        "vil-3":  { "type": "villager"  },
        "scout-1":{ "type": "scout"     },
        "tc-1":   { "type": "tc"        }
    }

    Valid unit types:
    - "villager"
    - "scout"
    - "tc" (town center)
    - Any building defined in constants.BUILDINGS
    - Any unit type defined in constants.UNITS (archer ranges, stables, etc.)

    ---------------------------------------------------------------------
    4. actions (optional but usually provided)
    ---------------------------------------------------------------------
    A dictionary mapping unit IDs → list of action objects.

    Example:
    {
        "vil-1": [
            {
                "action_type": "build",
                "start": 0,
                "end": 25,
                "target": null,
                "params": { "building_type": "House" }
            }
        ],
        "tc-1": [
            {
                "action_type": "produce",
                "start": 0,
                "end": 25,
                "target": null,
                "params": { "unit_type": "Villager" }
            }
        ]
    }

    ---------------------------------------------------------------------
    ACTION FORMAT
    ---------------------------------------------------------------------
    {
        "action_type": string,       # one of:
                                     #   "gather", "walk", "idle",
                                     #   "build", "produce", "research",
                                     #   "lure_deer", "lure_boar"
        "start": int,                # start time in seconds
        "end": int | null,           # end time in seconds (null = infinite)
        "target": string | null,     # resource node id (for gather)
        "params": { ... }            # action-specific parameters
    }

    Specific params:
    - gather:    { "resource": "Wood" }
    - build:     { "building_type": "House" }
    - produce:   { "unit_type": "Villager" }
    - research:  { "tech": "Loom" }
    - lure_deer: {}
    - lure_boar: {}

    ---------------------------------------------------------------------
    5. max_time (optional)
    ---------------------------------------------------------------------
    Total simulation duration in seconds. Defaults to 600 if omitted.

    =====================================================================
    RESPONSE FORMAT
    =====================================================================

    Returns JSON:

    {
        "time": [0, 1, 2, ...],          # timeline in seconds
        "resources": {
            "food":  [...],
            "wood":  [...],
            "gold":  [...],
            "stone": [...]
        },
        "age": "Dark" | "Feudal" | "Castle" | ...,
        "units": {
            "vil-1": {
                "type": "villager",
                "actions": [
                    {
                        "kind": "gather",
                        "start": 0,
                        "end": 23,
                        "data": { "resource": "Sheep" }
                    },
                    {
                        "kind": "walk",
                        "start": 23,
                        "end": 28
                    },
                    ...
                ]
            },
            "tc-1": {
                "type": "tc",
                "actions": [
                    {
                        "kind": "produce",
                        "start": 0,
                        "end": 25,
                        "data": { "unit_type": "Villager" }
                    }
                ]
            }
        },
        "resource_nodes": {
            "sheep-1": {
                "type": "sheep",
                "remaining": 53.2,
                "workers": ["vil-1","vil-2"]
            },
            "build-House-12": {
                "type": "building_work",
                "remaining": 4.1,
                "workers": ["vil-3"]
            }
        }
    }

    ---------------------------------------------------------------------
    RETURN FIELD DETAILS
    ---------------------------------------------------------------------

    time:
        Array of timestamps (1-second ticks) for the entire simulation.

    resources.*:
        Parallel arrays showing resource totals over time.

    age:
        Player age state at the end of the simulation.

    units:
        Every unit’s full action timeline,
        including autogenerated idle/walk transitions.

    resource_nodes:
        All active resource pools at the end of the sim,
        including:
        - sheep food remaining
        - deer pools discovered through luring
        - building construction nodes
        - production/research nodes
        - wood/gold/stone/berries depletion

    This structure allows the frontend to reconstruct:
        - Villager timelines on a chart
        - Resource curves
        - Build completion timings
        - Idle time analysis
        - Optimization hints

    =====================================================================
    SUMMARY
    =====================================================================

    This endpoint simulates an AoE2 economy from an arbitrary starting
    state, arbitrary unit list, and arbitrary unit action timelines.
    The output contains everything needed to visualise a build order,
    detect mistakes, and auto-generate improvement suggestions.
    """

    payload = request.get_json(force=True) or {}
    result = simulate_build_order(payload)
    if payload:
        return jsonify({
            **result,
            "payload": payload,
        })
    return result


@build_orders_bp.route("/api/available-actions", methods=["POST"])
def api_available_actions():
    """
    Get available actions for a unit type based on current game state.

    Request JSON:
    {
        "unit_type": "villager" | "scout" | "tc" | "Barracks" | ...,
        "units": [
            {"type": "Barracks"},
            {"type": "Mill"},
            ...
        ],
        "techs": ["Feudal", "Loom", ...]
    }

    Response JSON:
    {
        "actions": [
            {
                "kind": "gather",
                "params": {"resource": "sheep"},
                "label": "Gather Sheep"
            },
            {
                "kind": "build",
                "params": {"building_type": "House"},
                "label": "Build House",
                "cost": {"wood": 30},
                "duration": 25
            },
            ...
        ]
    }
    """
    data = request.get_json(force=True) or {}
    unit_type = data.get("unit_type")
    units = data.get("units", [])
    techs = data.get("techs", [])

    if not unit_type:
        return jsonify({"error": "unit_type is required"}), 400

    try:
        actions = get_available_actions(unit_type, units, techs)
        return jsonify({"actions": actions})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@build_orders_bp.route("/api/pre-loaded/list")
def api_pre_loaded_list():
    """List all available pre-loaded build orders."""
    build_orders_dir = Path(__file__).parent.parent / "pre_loaded_build_orders"
    if not build_orders_dir.exists():
        return jsonify([])

    build_orders = []
    for json_file in build_orders_dir.glob("*.json"):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                build_orders.append({
                    "id": json_file.stem,  # filename without .json
                    "name": data.get("name", json_file.stem),
                })
        except Exception:
            # Skip invalid files
            continue

    # Sort by name
    build_orders.sort(key=lambda x: x["name"])
    return jsonify(build_orders)


@build_orders_bp.route("/api/pre-loaded/<build_order_id>")
def api_pre_loaded_get(build_order_id):
    """Get a specific pre-loaded build order by ID."""
    build_orders_dir = Path(__file__).parent.parent / "pre_loaded_build_orders"
    json_file = build_orders_dir / f"{build_order_id}.json"

    if not json_file.exists():
        return jsonify({"error": "Build order not found"}), 404

    try:
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return jsonify(data)
    except Exception as e:
        return jsonify({"error": f"Error loading build order: {str(e)}"}), 500
