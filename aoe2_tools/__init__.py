from flask import Flask
from .routes.main import main_bp
from .routes.build_orders import build_orders_bp


def create_app():
    app = Flask(__name__)

    # Register blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(build_orders_bp, url_prefix="/build-orders")

    return app
