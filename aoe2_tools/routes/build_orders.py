"""
Build order routes
"""
from flask import Blueprint, render_template, jsonify
from aoe2_tools.services.build_orders import BuildOrderService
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
