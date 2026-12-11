from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


# Temporary: no users exist yet. Phase 3 replaces this with a real loader.
@login_manager.user_loader
def load_user(user_id):
    return None