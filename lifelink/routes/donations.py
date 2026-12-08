from datetime import date

from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user

from decorators import role_required
from extensions import db
from models import BloodRequest, DonationRecord, DonorResponse
from validators import clean

donations_bp = Blueprint("donations", __name__, url_prefix="/hospital")


@donations_bp.route("/requests/<int:request_id>/donations", methods=["POST"])
@role_required("hospital")
def record(request_id):
    profile = current_user.hospital_profile
    blood_request = db.session.get(BloodRequest, request_id)
    if profile is None or blood_request is None or blood_request.hospital_id != profile.id:
        abort(404)

    back = redirect(url_for("hospital.request_detail", request_id=blood_request.id))

    if not profile.is_verified:
        flash("Only verified hospitals can record donations.", "danger")
        return back

    donor_text = clean(request.form.get("donor_id"))
    if not (donor_text.isascii() and donor_text.isdigit()):
        flash("Invalid donor.", "danger")
        return back
    donor_id = int(donor_text)

    # Only donors who ACCEPTED this request can be recorded
    accepted = DonorResponse.query.filter_by(
        request_id=blood_request.id, donor_id=donor_id, status="accepted",
    ).first()
    if accepted is None:
        flash("Only donors who accepted this request can be recorded.", "danger")
        return back

    already = DonationRecord.query.filter_by(
        request_id=blood_request.id, donor_id=donor_id,
    ).first()
    if already:
        flash("A donation is already recorded for this donor and request.", "danger")
        return back

    db.session.add(DonationRecord(
        donor_id=donor_id,
        hospital_id=profile.id,
        request_id=blood_request.id,
        donation_date=date.today(),
        units=1,
        status="pending",
        notes="Recorded by the hospital. Awaiting administrator verification.",
    ))
    db.session.commit()

    flash("Donation recorded. It counts only after an administrator verifies it.", "success")
    return back