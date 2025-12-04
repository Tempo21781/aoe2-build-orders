"""
Build order routes
"""
from flask import Blueprint, render_template, jsonify, request
from aoe2_tools.services.build_orders import BuildOrderService
from aoe2_tools.services.build_orders import (
    simulate,
    SimSettings,
    PlannedStep,
    StepTrigger,
)
from aoe2_tools.services.data_loader import get_civs, get_available_maps, get_map_data

build_orders_bp = Blueprint(
    'build_orders', __name__, url_prefix='/build-orders'
)


@build_orders_bp.route('/')
def list_build_orders():
    """List all build orders"""
    civs = get_civs() or []
    maps = get_available_maps()
    return render_template('build_orders.html', civs=civs, maps=maps)


build_order_service = BuildOrderService()


@build_orders_bp.route('/api/list')
def api_list():
    """API endpoint to get list of build orders"""
    build_orders = build_order_service.get_all_build_orders()
    return jsonify(build_orders)


@build_orders_bp.route('/api/<int:build_order_id>')
def api_get(build_order_id):
    """API endpoint to get a specific build order"""
    build_order = build_order_service.get_build_order(build_order_id)
    if build_order:
        return jsonify(build_order)
    return jsonify({'error': 'Build order not found'}), 404


@build_orders_bp.route('/api/map/<map_name>')
def api_map(map_name):
    """API endpoint to get map data"""
    map_data = get_map_data(map_name)
    if map_data:
        return jsonify(map_data)
    return jsonify({'error': 'Map not found'}), 404


@build_orders_bp.route("/simulate", methods=["POST"])
def simulate_build_order():
    """
    Run the build-order simulation for the given steps.

    Expected JSON shape from the frontend:

    {
      "steps": [
        {
          "at": { "kind": "at_time", "value": 0 },
          "actor_type": "TC",
          "action_type": "TC_QUEUE_VILS",
          "params": { "count": 3 }
        },
        {
          "at": { "kind": "at_villager_pop", "value": 3 },
          "actor_type": "Villagers",
          "action_type": "VIL_ASSIGN_GATHER",
          "params": { "count": 3, "resource_type": "Sheep" }
        }
      ],
      "max_time": 600  # optional, seconds
    }
    """
    payload = request.get_json(force=True) or {}
    raw_steps = payload.get("steps", [])
    max_time = int(payload.get("max_time", 15 * 60))

    # Convert raw JSON steps into PlannedStep objects
    steps: list[PlannedStep] = []
    for i, raw in enumerate(raw_steps, start=1):
        at_raw = raw.get("at", {})
        trigger = StepTrigger(
            kind=at_raw.get("kind", "at_time"),
            value=int(at_raw.get("value", 0)),
        )

        step = PlannedStep(
            id=i,
            at=trigger,
            actor_type=raw.get("actor_type", "TC"),
            action_type=raw.get("action_type", "TC_QUEUE_VILS"),
            params=raw.get("params", {}) or {},
        )
        steps.append(step)

    settings = SimSettings(
        max_time=max_time,
        # let the stop-when-TC-idle logic kick in
        stop_when_tc_idle=True,
    )

    result = simulate(steps, settings)

    # Serialise result into JSON the frontend can easily consume
    response = {
        "time": result.state.time_series,
        "resources": {
            "food": result.state.food_series,
            "wood": result.state.wood_series,
            "gold": result.state.gold_series,
            "stone": result.state.stone_series,
        },
        "age": result.state.age,
        "villagers": [
            {
                "id": vid,
                "tasks": [
                    {
                        "kind": task.kind,
                        "start_time": task.start_time,
                        "end_time": task.end_time,
                        "data": task.data,
                    }
                    for task in tasks
                ],
            }
            for vid, tasks in result.villager_timelines.items()
        ],
    }

    return jsonify(response)
