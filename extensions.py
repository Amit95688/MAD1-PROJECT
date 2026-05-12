from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

bcrypt = Bcrypt()
csrf = CSRFProtect()
login_manager = LoginManager()

login_manager.login_view = "login"
login_manager.login_message_category = "info"


def init_extensions(app):
    bcrypt.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
