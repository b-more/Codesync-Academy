from flask import Flask
import os

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
    app.config['API_URL'] = os.environ.get('API_URL', 'http://localhost:14003')

    from . import routes
    app.register_blueprint(routes.bp)

    return app
