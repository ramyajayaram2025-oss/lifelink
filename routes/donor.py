from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from decorators import role_required
from extensions import db
from models import (
    BLOOD_GROUPS, RESPONSE_STATUSES, BloodRequest, DonorResponse,
    HospitalProfile, User, utcnow,
)
from services.matching_service import display_name
from services.notification_service import create_notification
from validators import (
    clean, parse_coordinates, validate_blood_group, validate_name,
    validate_phone, validate_place, validate_short_message,
)

donor_bp = Blueprint("donor", __name__, url_prefix="/donor")

CHAMPION_TARGET = 5  # verified donations needed for special recognition
URGENCY_ORDER = {"critical": 0, "high": 1, "normal": 2}


def own_profile():
    profile = current_user.donor_profile
    if profile is None:
        abort(404)
    return profile


def request_matches_donor(profile, blood_request):
    """A donor can see a request with the same blood group in the same city."""
    return (
        blood_request.blood_group == profile.blood_group
        and blood_request.city.lower() == profile.city.lower()
    )


def open_requests_for(profile):
    """Open requests from verified hospitals that match this donor."""
    found = (
        BloodRequest.query
        .join(HospitalProfile, BloodRequest.hospital_id == HospitalProfile.id)
        .join(User, HospitalProfile.user_id == User.id)
        .filter(
            BloodRequest.status == "open",
            BloodRequest.blood_group == profile.blood_group,
            func.lower(BloodRequest.city) == profile.city.lower(),
            HospitalProfile.verification_status == "verified",
            User.is_blocked.is_(False),
        )
        .all()
    )
    found.sort(key=lambda r: r.created_at, reverse=True)           # newest first
    found.sort(key=lambda r: URGENCY_ORDER.get(r.urgency, 3))      # critical first
    return found


@donor_bp.route("/dashboard")
@role_required("donor")
def dashboard():
    profile = own_profile()

    donations = sorted(profile.donations, key=lambda d: d.donation_date, reverse=True)
    verified = profile.verified_donation_count  # unverified ones are not counted
    remaining = max(CHAMPION_TARGET - verified, 0)
    progress = int(min(verified / CHAMPION_TARGET, 1) * 100)

    # Matching emergency requests (only shown to donors who are available)
    alerts = []
    if profile.is_available:
        responses = {resp.request_id: resp for resp in profile.responses}
        for blood_request in open_requests_for(profile):
            alerts.append({"request": blood_request, "response": responses.get(blood_request.id)})

    return render_template(
        "donor/dashboard.html",
        profile=profile, donations=donations, verified=verified,
        remaining=remaining, progress=progress, target=CHAMPION_TARGET,
        alerts=alerts,
    )


@donor_bp.route("/requests/<int:request_id>/respond", methods=["POST"])
@role_required("donor")
def respond(request_id):
    profile = own_profile()
    blood_request = db.session.get(BloodRequest, request_id)
    if blood_request is None or not request_matches_donor(profile, blood_request):
        abort(404)

    if blood_request.status != "open":
        flash("This request is no longer open.", "danger")
        return redirect(url_for("donor.dashboard"))
    if not profile.is_available:
        flash("Please mark yourself as available before responding.", "danger")
        return redirect(url_for("donor.dashboard"))

    status = clean(request.form.get("status"))
    message = clean(request.form.get("message"))
    error = validate_short_message(message)
    if status not in RESPONSE_STATUSES:
        error = "Invalid response."
    if error:
        flash(error, "danger")
        return redirect(url_for("donor.dashboard"))

    existing = DonorResponse.query.filter_by(
        request_id=blood_request.id, donor_id=profile.id,
    ).first()
    if existing:
        existing.status = status
        existing.message = message or None
        existing.responded_at = utcnow()
    else:
        db.session.add(DonorResponse(
            request_id=blood_request.id, donor_id=profile.id,
            status=status, message=message or None,
        ))

    # Tell the hospital
    create_notification(
        blood_request.hospital.user_id,
        f"{display_name(profile.full_name)} {status} your {blood_request.blood_group} request.",
        url_for("hospital.request_detail", request_id=blood_request.id),
        blood_request.id,
    )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Your response could not be saved. Please try again.", "danger")
        return redirect(url_for("donor.dashboard"))

    if status == "accepted":
        flash("You accepted this request. The hospital can now see your name and phone number.", "success")
    else:
        flash("You declined this request.", "success")
    return redirect(url_for("donor.dashboard") + "#alerts")


@donor_bp.route("/availability", methods=["POST"])
@role_required("donor")
def toggle_availability():
    profile = own_profile()
    profile.is_available = not profile.is_available
    db.session.commit()
    if profile.is_available:
        flash("You are now marked as available to donate.", "success")
    else:
        flash("You are now marked as not available.", "success")
    return redirect(url_for("donor.dashboard"))


@donor_bp.route("/profile", methods=["GET", "POST"])
@role_required("donor")
def edit_profile():
    profile = own_profile()

    def show_form(form):
        return render_template(
            "donor/profile.html", form=form, profile=profile, blood_groups=BLOOD_GROUPS,
        )

    if request.method == "GET":
        return show_form({
            "full_name": profile.full_name,
            "phone": profile.phone,
            "blood_group": profile.blood_group,
            "city": profile.city,
            "area": profile.area,
            "is_available": profile.is_available,
        })

    form = {
        "full_name": clean(request.form.get("full_name")),
        "phone": clean(request.form.get("phone")),
        "blood_group": clean(request.form.get("blood_group")),
        "city": clean(request.form.get("city")),
        "area": clean(request.form.get("area")),
        "is_available": request.form.get("is_available") == "on",
    }
    checks = [
        validate_name(form["full_name"], "Full name"),
        validate_phone(form["phone"]),
        validate_blood_group(form["blood_group"]),
        validate_place(form["city"], "City"),
        validate_place(form["area"], "Area"),
    ]
    errors = [message for message in checks if message]
    if errors:
        for message in errors:
            flash(message, "danger")
        return show_form(form)

    profile.full_name = form["full_name"]
    profile.phone = form["phone"]
    profile.blood_group = form["blood_group"]
    profile.city = form["city"]
    profile.area = form["area"]
    profile.is_available = form["is_available"]
    db.session.commit()

    flash("Your profile has been updated.", "success")
    return redirect(url_for("donor.edit_profile"))


@donor_bp.route("/location", methods=["POST"])
@role_required("donor")
def share_location():
    profile = own_profile()

    # Location is saved only with the donor's explicit consent
    if request.form.get("location_consent") != "on":
        flash("Please tick the consent box before sharing your location.", "danger")
        return redirect(url_for("donor.edit_profile"))

    lat, lng, error = parse_coordinates(
        clean(request.form.get("lat")), clean(request.form.get("lng")),
    )
    if error or lat is None:
        flash(error or "Your location was not received. You can still use your city and area.", "danger")
        return redirect(url_for("donor.edit_profile"))

    # Rounded to 2 decimals (about 1 km) so the exact location is never stored
    profile.latitude = round(lat, 2)
    profile.longitude = round(lng, 2)
    profile.location_consent = True
    profile.location_updated_at = utcnow()
    db.session.commit()

    flash("Your approximate location was saved. You can remove it at any time.", "success")
    return redirect(url_for("donor.edit_profile"))


@donor_bp.route("/location/remove", methods=["POST"])
@role_required("donor")
def remove_location():
    profile = own_profile()
    profile.latitude = None
    profile.longitude = None
    profile.location_consent = False
    profile.location_updated_at = None
    db.session.commit()

    flash("Your location was removed.", "success")
    return redirect(url_for("donor.edit_profile"))