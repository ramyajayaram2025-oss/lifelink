import os

# Use a temporary in-memory database for tests (never your real one)
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key"

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app import app as flask_app
from extensions import db
from services.streak_service import streak_summary

TODAY = date(2026, 12, 10)


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    with flask_app.app_context():
        # Safety check: never create or drop tables in the real database
        assert flask_app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite://"
        db.create_all()
        yield flask_app.test_client()
        db.session.remove()
        db.drop_all()


def make_profile(rows):
    """A fake donor profile with (status, date) donation rows."""
    return SimpleNamespace(
        donations=[SimpleNamespace(status=s, donation_date=d) for s, d in rows]
    )


def test_homepage_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Every Drop Counts" in response.data


def test_protected_pages_redirect_to_login(client):
    for url, login in [
        ("/donor/dashboard", "/donor/login"),
        ("/hospital/dashboard", "/hospital/login"),
        ("/admin/dashboard", "/admin/login"),
    ]:
        response = client.get(url)
        assert response.status_code == 302
        assert login in response.headers["Location"]


def test_find_donors_requires_login(client):
    response = client.get("/find-donors?blood_group=O%2B")
    assert response.status_code == 302
    assert "/hospital/login" in response.headers["Location"]


def test_password_is_hashed(client):
    from models import User
    user = User(email="x@lifelink.test", role="donor")
    user.set_password("Donor@12345")
    assert user.password_hash != "Donor@12345"
    assert user.check_password("Donor@12345")
    assert not user.check_password("wrong-password")


def test_donor_can_register_and_see_dashboard(client):
    response = client.post("/donor/register", data={
        "full_name": "Test Donor",
        "email": "testdonor@lifelink.test",
        "phone": "+91 00000 90001",
        "blood_group": "O+",
        "city": "Bengaluru",
        "area": "Indiranagar",
        "password": "Donor@12345",
        "confirm_password": "Donor@12345",
        "confirm_adult": "on",
        "is_available": "on",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"Hello, Test Donor" in response.data


def test_five_verified_donations_earn_champion_badge():
    rows = [("verified", TODAY - timedelta(days=30 + 120 * i)) for i in range(5)]
    summary = streak_summary(make_profile(rows), today=TODAY)
    assert summary["verified"] == 5
    assert summary["current_streak"] == 5
    assert summary["champion"] is True


def test_pending_donations_are_not_counted():
    rows = [("verified", TODAY - timedelta(days=30)),
            ("pending", TODAY - timedelta(days=10)),
            ("rejected", TODAY - timedelta(days=5))]
    summary = streak_summary(make_profile(rows), today=TODAY)
    assert summary["verified"] == 1
    assert summary["champion"] is False


def test_old_donation_breaks_the_current_streak():
    rows = [("verified", TODAY - timedelta(days=400))]
    summary = streak_summary(make_profile(rows), today=TODAY)
    assert summary["longest_streak"] == 1
    assert summary["current_streak"] == 0