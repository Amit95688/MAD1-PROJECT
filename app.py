import os
from pathlib import Path

from flask import Flask, render_template

from config import Config
from create_db import UserAuth, db
from extensions import init_extensions, login_manager
from routes import register_all
from extensions import bcrypt


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    init_extensions(app)

    @login_manager.user_loader
    def load_user(user_id):
        if user_id is None:
            return None
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None
        return db.session.get(UserAuth, uid)

    register_all(app)

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error404.html"), 404

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error403.html"), 403

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return render_template("error500.html"), 500

    return app


def _init_db(app):
    with app.app_context():
        db.create_all()
        upload_dir = Path(app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(parents=True, exist_ok=True)

        admin_email = app.config.get("ADMIN_EMAIL", "admin@institute.edu").strip().lower()
        admin_password = app.config.get("ADMIN_PASSWORD", "admin123")
        existing_admin = UserAuth.query.filter_by(email=admin_email, role="admin").first()
        if not existing_admin:
            admin_user = UserAuth(
                email=admin_email,
                password_hash=bcrypt.generate_password_hash(admin_password).decode("utf-8"),
                role="admin",
            )
            db.session.add(admin_user)
        else:
            existing_admin.password_hash = bcrypt.generate_password_hash(admin_password).decode("utf-8")
            existing_admin.is_active_account = True

        db.session.commit()


app = create_app()
_init_db(app)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(debug=True, host="127.0.0.1", port=port)
