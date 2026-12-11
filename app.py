import os
from flask import Flask
from flask_login import current_user
from config import Config
from extensions import db, login_manager, csrf


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.donor_login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "danger"

    import models  # noqa: F401  (registers the tables and the user loader)
    from models import Notification
    from services.streak_service import streak_summary

    from routes.main import main_bp
    from routes.auth import auth_bp
    from routes.donor import donor_bp
    from routes.hospital import hospital_bp
    from routes.notifications import notifications_bp
    from routes.admin import admin_bp
    from routes.donations import donations_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(donor_bp)
    app.register_blueprint(hospital_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(donations_bp)

    # Lets templates call streak_summary(profile)
    app.jinja_env.globals["streak_summary"] = streak_summary

    @app.context_processor
    def inject_unread_count():
        """Makes 'unread_count' available in every template (for the bell icon)."""
        if current_user.is_authenticated:
            count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False,
            ).count()
            return {"unread_count": count}
        return {"unread_count": 0}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")