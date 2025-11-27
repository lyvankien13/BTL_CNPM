from flask import Flask
from flask_socketio import SocketIO

socketio = SocketIO(cors_allowed_origins="*")

def create_app():
    app = Flask(__name__)
    app.secret_key = 'super_secret_key'

    from .auth import auth_bp
    from .chat import chat_bp
    from .admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(admin_bp)

    socketio.init_app(app)
    return app
