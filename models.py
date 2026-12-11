from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db, login_manager

# Allowed values used across the project
BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
URGENCY_LEVELS = ["critical", "high", "normal"]
REQUEST_STATUSES = ["open", "fulfilled", "cancelled"]
HOSPITAL_STATUSES = ["pending", "verified", "rejected"]
DONATION_STATUSES = ["pending", "verified", "rejected"]
RESPONSE_STATUSES = ["accepted", "declined"]


def utcnow():
    """Current UTC time (stored without timezone, which SQLite prefers)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    """A login account. role is 'donor', 'hospital' or 'admin'."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    is_blocked = db.Column(db.Boolean, default=False, nullable=False)
    is_flagged = db.Column(db.Boolean, default=False, nullable=False)
    flag_reason = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    donor_profile = db.relationship(
        "DonorProfile", back_populates="user", uselist=False,
        cascade="all, delete-orphan",
    )
    hospital_profile = db.relationship(
        "HospitalProfile", back_populates="user", uselist=False,
        foreign_keys="HospitalProfile.user_id", cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan",
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        # Flask-Login uses this: blocked accounts cannot log in
        return not self.is_blocked


class DonorProfile(db.Model):
    __tablename__ = "donor_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    blood_group = db.Column(db.String(3), nullable=False)
    city = db.Column(db.String(60), nullable=False)
    area = db.Column(db.String(60), nullable=False)
    is_available = db.Column(db.Boolean, default=True, nullable=False)

    # Location is optional and only saved if the donor gives consent
    location_consent = db.Column(db.Boolean, default=False, nullable=False)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    location_updated_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="donor_profile")
    responses = db.relationship(
        "DonorResponse", back_populates="donor", cascade="all, delete-orphan",
    )
    donations = db.relationship(
        "DonationRecord", back_populates="donor", cascade="all, delete-orphan",
    )

    @property
    def verified_donation_count(self):
        # Unverified donations are never counted
        return sum(1 for d in self.donations if d.status == "verified")


class HospitalProfile(db.Model):
    __tablename__ = "hospital_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    hospital_name = db.Column(db.String(150), nullable=False)
    registration_number = db.Column(db.String(60), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(60), nullable=False)
    area = db.Column(db.String(60), nullable=False)
    contact_phone = db.Column(db.String(20), nullable=False)

    verification_status = db.Column(db.String(20), default="pending", nullable=False)
    verified_at = db.Column(db.DateTime)
    verified_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="hospital_profile", foreign_keys=[user_id])
    requests = db.relationship(
        "BloodRequest", back_populates="hospital", cascade="all, delete-orphan",
    )

    @property
    def is_verified(self):
        return self.verification_status == "verified"


class BloodRequest(db.Model):
    __tablename__ = "blood_requests"

    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospital_profiles.id"), nullable=False)
    hospital_name = db.Column(db.String(150), nullable=False)
    blood_group = db.Column(db.String(3), nullable=False)
    units_required = db.Column(db.Integer, nullable=False)
    urgency = db.Column(db.String(20), default="normal", nullable=False)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(60), nullable=False)
    area = db.Column(db.String(60), nullable=False)
    contact_info = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    status = db.Column(db.String(20), default="open", nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    hospital = db.relationship("HospitalProfile", back_populates="requests")
    responses = db.relationship(
        "DonorResponse", back_populates="request", cascade="all, delete-orphan",
    )


class DonorResponse(db.Model):
    __tablename__ = "donor_responses"
    __table_args__ = (
        # A donor can respond to one request only once
        db.UniqueConstraint("request_id", "donor_id", name="uq_request_donor"),
    )

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id"), nullable=False)
    donor_id = db.Column(db.Integer, db.ForeignKey("donor_profiles.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False)  # accepted / declined
    message = db.Column(db.String(255))
    responded_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    request = db.relationship("BloodRequest", back_populates="responses")
    donor = db.relationship("DonorProfile", back_populates="responses")


class DonationRecord(db.Model):
    __tablename__ = "donation_records"

    id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donor_profiles.id"), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospital_profiles.id"))
    request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id"))
    donation_date = db.Column(db.Date, nullable=False)
    units = db.Column(db.Integer, default=1, nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False)
    verified_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    verified_at = db.Column(db.DateTime)
    notes = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    donor = db.relationship("DonorProfile", back_populates="donations")
    hospital = db.relationship("HospitalProfile")
    request = db.relationship("BloodRequest")


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id"))
    message = db.Column(db.String(255), nullable=False)
    link = db.Column(db.String(255))
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="notifications")


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login calls this on every request to find the logged-in user."""
    user = db.session.get(User, int(user_id))
    if user is not None and user.is_blocked:
        return None  # blocked accounts are logged out immediately
    return user