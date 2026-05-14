from app import app
from extensions import db
from seed import seed_demo_data


with app.app_context():
    db.drop_all()
    db.create_all()
    seed_demo_data()
    print("SQLite database initialized with demo data.")
