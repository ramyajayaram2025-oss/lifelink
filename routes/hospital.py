from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user
from sqlalchemy.exc import IntegrityError

from decorators import role_required
from extensions import db
from models import (
    BLOOD_GROUPS, REQUEST_STATUSES, URGENCY_LEVELS,
    BloodRequest, HospitalProfile, User,
)
from services.matching_service import display_name
from services.notification_service import notify_matching_donors
from validators import (
    clean, validate_address, validate_blood_group, validate_choice,
    validate_description, validate_email, validate_hospital_name,
    validate_password, validate_phone, validate_place,
    validate_registration_number, validate_units,
)

hospital_bp = Blueprint("hospital", __name__, url_prefix="/hospital")


def landing_for(user):
    """Where a logged-in person goes if they open a hospital login page."""
    if user.role == "hospital":
        return url_for("hospital.dashboard")
    if user.role == "donor":
        return url_for("donor.dashboard")
    return url_for("main.index")


def get_own_request(request_id):
    """Find a request that belongs to the logged-in hospital, or show 404."""
    profile = current_user.hospital_profile
    blood_request = db.session.get(BloodRequest, request_id)
    if profile is None or blood_request is None or blood_request.hospital_id != profile.id:
        abort(404)
    return blood_request


# ---------------------------------------------------------------- register
@hospital_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(landing_for(current_user))

    if request.method == "GET":
        return render_template("hospital/register.html", form={})

    form = {
        "hospital_name": clean(request.form.get("hospital_name")),
        "registration_number": clean(request.form.get("registration_number")).upper(),
        "email": clean(request.form.get("email")).lower(),
        "contact_phone": clean(request.form.get("contact_phone")),
        "address": clean(request.form.get("address")),
        "city": clean(request.form.get("city")),
        "area": clean(request.form.get("area")),
    }
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")
    authorised = request.form.get("confirm_authorised") == "on"

    checks = [
        validate_hospital_name(form["hospital_name"]),
        validate_registration_number(form["registration_number"]),
        validate_email(form["email"]),
        validate_phone(form["contact_phone"]),
        validate_address(form["address"]),
        validate_place(form["city"], "City"),
        validate_place(form["area"], "Area"),
        validate_password(password),
    ]
    errors = [message for message in checks if message]

    if password != confirm:
        errors.append("Passwords do not match.")
    if not authorised:
        errors.append("Please confirm that you are an authorised representative of this hospital.")
    if not errors and User.query.filter_by(email=form["email"]).first():
        errors.append("An account with this email already exists.")
    if not errors and HospitalProfile.query.filter_by(
            registration_number=form["registration_number"]).first():
        errors.append("A hospital with this registration number is already registered.")

    if errors:
        for message in errors:
            flash(message, "danger")
        return render_template("hospital/register.html", form=form)

    user = User(email=form["email"], role="hospital")
    user.set_password(password)  # stores only the hash
    try:
        db.session.add(user)
        db.session.flush()
        db.session.add(HospitalProfile(
            user_id=user.id,
            hospital_name=form["hospital_name"],
            registration_number=form["registration_number"],
            address=form["address"],
            city=form["city"],
            area=form["area"],
            contact_phone=form["contact_phone"],
            verification_status="pending",  # an administrator must verify it
        ))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("An account with this email already exists.", "danger")
        return render_template("hospital/register.html", form=form)

    login_user(user)
    flash("Registration received. An administrator must verify your hospital before you can post requests.", "success")
    return redirect(url_for("hospital.dashboard"))


# ------------------------------------------------------------------- login
@hospital_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(landing_for(current_user))

    email = ""
    if request.method == "POST":
        email = clean(request.form.get("email")).lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif user.role != "hospital":
            flash("This login is for hospitals only. Donors should use the Donor Login page.", "danger")
        elif not user.is_active:
            flash("This account has been blocked. Please contact LifeLink support.", "danger")
        else:
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("hospital.dashboard"))

    return render_template("hospital/login.html", email=email)


# --------------------------------------------------------------- dashboard
@hospital_bp.route("/dashboard")
@role_required("hospital")
def dashboard():
    profile = current_user.hospital_profile
    if profile is None:
        abort(404)

    blood_requests = sorted(profile.requests, key=lambda r: r.created_at, reverse=True)
    counts = {
        "open": sum(1 for r in blood_requests if r.status == "open"),
        "fulfilled": sum(1 for r in blood_requests if r.status == "fulfilled"),
        "cancelled": sum(1 for r in blood_requests if r.status == "cancelled"),
    }
    return render_template(
        "hospital/dashboard.html",
        profile=profile, blood_requests=blood_requests, counts=counts,
    )


# ------------------------------------------------------ emergency requests
@hospital_bp.route("/requests/new", methods=["GET", "POST"])
@role_required("hospital")
def new_request():
    profile = current_user.hospital_profile
    if profile is None:
        abort(404)

    # Only verified hospitals may post requests (checked on the server)
    if not profile.is_verified:
        flash("Only verified hospitals can post emergency requests. Please wait for administrator verification.", "danger")
        return redirect(url_for("hospital.dashboard"))

    def show_form(form):
        return render_template(
            "hospital/request_form.html", form=form,
            blood_groups=BLOOD_GROUPS, urgency_levels=URGENCY_LEVELS,
        )

    if request.method == "GET":
        return show_form({
            "hospital_name": profile.hospital_name,
            "address": profile.address,
            "city": profile.city,
            "area": profile.area,
            "contact_info": profile.contact_phone,
            "urgency": "high",
            "units_required": "1",
        })

    form = {
        "blood_group": clean(request.form.get("blood_group")),
        "units_required": clean(request.form.get("units_required")),
        "urgency": clean(request.form.get("urgency")),
        "hospital_name": clean(request.form.get("hospital_name")),
        "address": clean(request.form.get("address")),
        "city": clean(request.form.get("city")),
        "area": clean(request.form.get("area")),
        "contact_info": clean(request.form.get("contact_info")),
        "description": clean(request.form.get("description")),
    }

    checks = [
        validate_blood_group(form["blood_group"]),
        validate_units(form["units_required"]),
        validate_choice(form["urgency"], URGENCY_LEVELS, "urgency level"),
        validate_hospital_name(form["hospital_name"]),
        validate_address(form["address"]),
        validate_place(form["city"], "City"),
        validate_place(form["area"], "Area"),
        validate_phone(form["contact_info"]),
        validate_description(form["description"]),
    ]
    errors = [message for message in checks if message]

    if errors:
        for message in errors:
            flash(message, "danger")
        return show_form(form)

    blood_request = BloodRequest(
        hospital_id=profile.id,
        hospital_name=form["hospital_name"],
        blood_group=form["blood_group"],
        units_required=int(form["units_required"]),
        urgency=form["urgency"],
        address=form["address"],
        city=form["city"],
        area=form["area"],
        contact_info=form["contact_info"],
        description=form["description"] or None,
        status="open",
    )
    db.session.add(blood_request)
    db.session.flush()  # gives the request an id

    # Alert matching donors (saved together with the request)
    alerted = notify_matching_donors(blood_request)
    db.session.commit()

    flash(
        f"Emergency request posted. {alerted} matching donor{'' if alerted == 1 else 's'} alerted.",
        "success",
    )
    return redirect(url_for("hospital.request_detail", request_id=blood_request.id))


@hospital_bp.route("/requests/<int:request_id>")
@role_required("hospital")
def request_detail(request_id):
    blood_request = get_own_request(request_id)

    # A donor's phone number is shown only if that donor ACCEPTED this request
    rows = []
    for r in sorted(blood_request.responses, key=lambda x: x.responded_at, reverse=True):
        donor = r.donor
        accepted_it = r.status == "accepted"
        rows.append({
            "status": r.status,
            "message": r.message,
            "responded_at": r.responded_at,
            "name": donor.full_name if accepted_it else display_name(donor.full_name),
            "phone": donor.phone if accepted_it else None,
            "blood_group": donor.blood_group,
            "area": donor.area,
            "city": donor.city,
        })

    accepted = sum(1 for row in rows if row["status"] == "accepted")
    declined = sum(1 for row in rows if row["status"] == "declined")

    return render_template(
        "hospital/request_detail.html",
        blood_request=blood_request, rows=rows, accepted=accepted, declined=declined,
        statuses=REQUEST_STATUSES,
    )


@hospital_bp.route("/requests/<int:request_id>/status", methods=["POST"])
@role_required("hospital")
def update_status(request_id):
    blood_request = get_own_request(request_id)
    new_status = clean(request.form.get("status"))

    if new_status not in REQUEST_STATUSES:
        flash("Invalid status.", "danger")
    else:
        blood_request.status = new_status
        db.session.commit()
        flash(f"Request marked as {new_status}.", "success")

    return redirect(url_for("hospital.request_detail", request_id=blood_request.id))