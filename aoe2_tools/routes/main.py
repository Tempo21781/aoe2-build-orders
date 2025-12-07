"""
General pages and tools routes
"""
from flask import Blueprint, render_template

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Home page"""
    return render_template('index.html')


@main_bp.route('/tools')
def tools():
    """Tools page"""
    return render_template('tools.html')
