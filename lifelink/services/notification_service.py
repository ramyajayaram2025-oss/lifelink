from flask import url_for
from sqlalchemy import func

from extensions import db
from models import DonorProfile, Notification
from services.matching_service import available_donor_query


def send_sms(phone, text):
    """
    DEMO ONLY: prints the SMS to the terminal instead of sending it.
    A real SMS service would be called here (see "Future: real SMS" below).
    The phone number is masked so full numbers never appear in the log.
    """
    digits = "".join(ch for ch in phone if ch.isdigit())
    masked = "******" + digits[-4:]
    print(f"[DEMO SMS] To {masked}: {text}")


def create_notification(user_id, message, link=None, request_id=None):
    """Add one in-app notification (the caller commits)."""
    db.session.add(Notification(
        user_id=user_id, request_id=request_id, link=link, message=message[:255],
    ))


def notify_matching_donors(blood_request):
    """Alert available donors with the same blood group in the same city."""
    donors = (
        available_donor_query(blood_request.blood_group)
        .filter(func.lower(DonorProfile.city) == blood_request.city.lower())
        .all()
    )
    link = url_for("donor.dashboard") + "#alerts"
    message = (
        f"{blood_request.urgency.capitalize()} request: {blood_request.blood_group} blood needed "
        f"at {blood_request.hospital_name} ({blood_request.area}, {blood_request.city})."
    )
    for donor in donors:
        create_notification(donor.user_id, message, link, blood_request.id)
        send_sms(donor.phone, "LifeLink: " + message[:140])
    return len(donors)