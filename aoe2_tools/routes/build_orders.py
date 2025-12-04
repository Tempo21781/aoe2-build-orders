"""
Build order routes
"""
from flask import Blueprint, render_template, jsonify
from aoe2_tools.services.build_orders import BuildOrderService

build_orders_bp = Blueprint(
    'build_orders', __name__, url_prefix='/build-orders'
)
build_order_service = BuildOrderService()


@build_orders_bp.route('/')
def list_build_orders():
    """List all build orders"""
    return render_template('build_orders.html')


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
