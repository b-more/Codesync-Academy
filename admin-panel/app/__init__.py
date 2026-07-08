from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
import os

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
    app.config['API_URL'] = os.environ.get('API_URL', 'http://localhost:14003')
    app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', '/app/uploads')

    script_name = os.environ.get('SCRIPT_NAME', '')
    if script_name:
        app.config['APPLICATION_ROOT'] = script_name
        app.wsgi_app = ReverseProxied(app.wsgi_app, script_name)

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from . import routes
    app.register_blueprint(routes.bp)

    return app


class ReverseProxied:
    """Middleware to handle SCRIPT_NAME for reverse proxy setups."""
    def __init__(self, app, script_name):
        self.app = app
        self.script_name = script_name

    def __call__(self, environ, start_response):
        environ['SCRIPT_NAME'] = self.script_name
        path_info = environ.get('PATH_INFO', '')
        if path_info.startswith(self.script_name):
            environ['PATH_INFO'] = path_info[len(self.script_name):]
        return self.app(environ, start_response)
