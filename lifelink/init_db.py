from app import app
from extensions import db
import models  # noqa: F401

with app.app_context():
    db.create_all()
    print("Database created: instance/lifelink.db")
    print("Tables:", ", ".join(sorted(db.metadata.tables.keys())))