"""
Main Flask application for AOE2 Build Orders
"""
from flask import Flask
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

def create_app():
    """Application factory pattern"""
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Register blueprints
    from aoe2_tools.routes.main import main_bp
    from aoe2_tools.routes.build_orders import build_orders_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(build_orders_bp)
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)

