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
    from pathlib import Path
    # Explicitly set template folder to ensure it works on all platforms
    template_dir = Path(__file__).parent / 'templates'
    app = Flask(__name__, template_folder=str(template_dir))

    # Configuration
    app.config['SECRET_KEY'] = os.getenv(
        'SECRET_KEY', 'dev-secret-key-change-in-production')

    # Add route to serve images from /img/ (for compatibility with JavaScript)
    from flask import send_from_directory
    from pathlib import Path
    
    @app.route('/img/<path:filename>')
    def serve_img(filename):
        """Serve images from static/img directory"""
        static_dir = Path(app.root_path) / 'static' / 'img'
        return send_from_directory(static_dir, filename)
    
    # Add route to serve PDFs from /pdf/ (for compatibility)
    @app.route('/pdf/<path:filename>')
    def serve_pdf(filename):
        """Serve PDFs from static/pdf directory"""
        static_dir = Path(app.root_path) / 'static' / 'pdf'
        return send_from_directory(static_dir, filename)
    
    # Ensure JavaScript modules are served with correct MIME type and CORS headers
    from flask import request
    @app.after_request
    def set_js_mime_type(response):
        """Set correct MIME type for JavaScript modules"""
        if response.mimetype == 'application/octet-stream':
            path = response.headers.get('Content-Location', '')
            if path.endswith('.js'):
                response.headers['Content-Type'] = 'application/javascript; charset=utf-8'
        # Allow CORS for module imports
        if request.path.endswith('.js'):
            response.headers['Access-Control-Allow-Origin'] = '*'
        return response

    # Register blueprints
    from aoe2_tools.routes.main import main_bp
    from aoe2_tools.routes.build_orders import build_orders_bp
    from aoe2_tools.routes.tools import tools_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(build_orders_bp)
    app.register_blueprint(tools_bp)

    return app


if __name__ == '__main__':
    app = create_app()
    # Use port 5005 (5000 is in use, and 6000 is blocked by Chrome as unsafe)
    port = int(os.getenv('PORT', 5005))
    print(f'\n🚀 Server starting on http://127.0.0.1:{port}')
    print(f'🌐 Also available at http://localhost:{port}')
    print(f'📋 Try these URLs:')
    print(f'   - http://127.0.0.1:{port}/')
    print(f'   - http://localhost:{port}/')
    print(f'   - http://127.0.0.1:{port}/tools/villagers-required\n')
    app.run(debug=True, host='0.0.0.0', port=port)
