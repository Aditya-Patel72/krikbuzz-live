"""Flask extension instances (initialized in app factory)."""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_bcrypt import Bcrypt
from flask_socketio import SocketIO

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
bcrypt = Bcrypt()

# Socket.IO configured with path='/ws' inside init_app to satisfy the /ws contract.
socketio = SocketIO()
