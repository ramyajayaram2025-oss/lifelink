from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user

from decorators import role_required
from extensions import db
from models import (
    BLOOD_GROUPS, DONATION_STATUSES, HOSPITAL_STATUSES, REQUEST_STATUSES,
    BloodRequest, DonationRecord, DonorProfile, HospitalProfile, User, utcnow,
)
from services.matching_service import find_matching_donors
from services.notification_service import create_notification
from services.streak_service import CHAMPION_TARGET
from validators import clean

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
main_bp = Blueprint("main", __name__)

INDIAN_LOCATIONS = {
    "Bengaluru": ["Indiranagar", "Koramangala", "Whitefield", "Jayanagar", "HSR Layout", "Malleshwaram"],
    "Chennai": ["T. Nagar", "Anna Nagar", "Velachery", "Adyar", "Tambaram"],
    "Delhi": ["Karol Bagh", "Dwarka", "Rohini", "Lajpat Nagar", "Saket"],
    "Hyderabad": ["Banjara Hills", "Hitech City", "Secunderabad", "Gachibowli", "Madhapur"],
    "Kolkata": ["Salt Lake", "Park Street", "Ballygunge", "New Town", "Alipore"],
    "Mumbai": ["Andheri", "Bandra", "Dadar", "Powai", "Navi Mumbai"],
    "Pune": ["Kothrud", "Hinjewadi", "Baner", "Viman Nagar", "Aundh"],
}


# ------------------------------------------------------------------- login
@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("main.index"))

    email = ""
    if request.method == "POST":
        email = clean(request.form.get("email")).lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        # One message for every failure, so nothing is revealed about accounts
        if user is None or user.role != "admin" or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif not user.is_active:
            flash("This account has been blocked.", "danger")
        else:
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("admin.dashboard"))

    return render_template("admin/login.html", email=email)


# --------------------------------------------------------------- dashboard
@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    stats = {
        "donors": DonorProfile.query.count(),
        "hospitals": HospitalProfile.query.count(),
        "pending_hospitals": HospitalProfile.query.filter_by(verification_status="pending").count(),
        "open_requests": BloodRequest.query.filter_by(status="open").count(),
        "pending_donations": DonationRecord.query.filter_by(status="pending").count(),
        "flagged": User.query.filter_by(is_flagged=True).count(),
        "blocked": User.query.filter_by(is_blocked=True).count(),
    }
    return render_template("admin/dashboard.html", stats=stats)


# --------------------------------------------------------------- hospitals
@admin_bp.route("/hospitals")
@role_required("admin")
def hospitals():
    status = clean(request.args.get("status")) or "all"
    query = HospitalProfile.query
    if status in HOSPITAL_STATUSES:
        query = query.filter_by(verification_status=status)
    else:
        status = "all"
    items = query.order_by(HospitalProfile.created_at.desc()).all()
    return render_template(
        "admin/hospitals.html", hospitals=items, status=status, statuses=HOSPITAL_STATUSES,
    )


@admin_bp.route("/hospitals/<int:hospital_id>/status", methods=["POST"])
@role_required("admin")
def set_hospital_status(hospital_id):
    hospital = db.session.get(HospitalProfile, hospital_id)
    if hospital is None:
        abort(404)

    new_status = clean(request.form.get("status"))
    if new_status not in ("verified", "rejected"):
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.hospitals"))

    hospital.verification_status = new_status
    if new_status == "verified":
        hospital.verified_at = utcnow()
        hospital.verified_by_id = current_user.id
        create_notification(
            hospital.user_id,
            "Your hospital has been verified. You can now post emergency requests.",
            url_for("hospital.dashboard"),
        )
    else:
        hospital.verified_at = None
        hospital.verified_by_id = None
        create_notification(
            hospital.user_id,
            "Your hospital verification was not approved. Please contact LifeLink support.",
            url_for("hospital.dashboard"),
        )
    db.session.commit()

    flash(f"{hospital.hospital_name} marked as {new_status}.", "success")
    return redirect(url_for("admin.hospitals"))


# ---------------------------------------------------------------- accounts
@admin_bp.route("/accounts")
@role_required("admin")
def accounts():
    view = clean(request.args.get("view")) or "donors"
    if view == "hospitals":
        query = User.query.filter_by(role="hospital")
    elif view == "flagged":
        query = User.query.filter(User.role.in_(["donor", "hospital"]), User.is_flagged.is_(True))
    else:
        view = "donors"
        query = User.query.filter_by(role="donor")

    rows = []
    for user in query.order_by(User.created_at.desc()).all():
        if user.role == "donor" and user.donor_profile:
            p = user.donor_profile
            name = p.full_name
            detail = f"Donor - {p.blood_group} - {p.area}, {p.city}"
        elif user.role == "hospital" and user.hospital_profile:
            p = user.hospital_profile
            name = p.hospital_name
            detail = f"Hospital - {p.verification_status} - {p.area}, {p.city}"
        else:
            name = user.email
            detail = user.role
        rows.append({
            "id": user.id,
            "name": name,
            "detail": detail,
            "email": user.email,
            "is_blocked": user.is_blocked,
            "is_flagged": user.is_flagged,
            "flag_reason": user.flag_reason,
            "created_at": user.created_at,
        })
    return render_template("admin/accounts.html", rows=rows, view=view)


def get_manageable_user(user_id):
    """Admins can manage donors and hospitals, never other admins."""
    user = db.session.get(User, user_id)
    if user is None or user.role == "admin":
        abort(404)
    return user


@admin_bp.route("/users/<int:user_id>/block", methods=["POST"])
@role_required("admin")
def toggle_block(user_id):
    user = get_manageable_user(user_id)
    user.is_blocked = not user.is_blocked
    db.session.commit()
    flash(f"{user.email} has been {'blocked' if user.is_blocked else 'unblocked'}.", "success")
    return redirect(url_for("admin.accounts", view=clean(request.form.get("view"))))


@admin_bp.route("/users/<int:user_id>/flag", methods=["POST"])
@role_required("admin")
def flag_user(user_id):
    user = get_manageable_user(user_id)
    reason = clean(request.form.get("reason"))
    view = clean(request.form.get("view"))
    if not 3 <= len(reason) <= 255:
        flash("Please give a reason of 3 to 255 characters.", "danger")
        return redirect(url_for("admin.accounts", view=view))
    user.is_flagged = True
    user.flag_reason = reason
    db.session.commit()
    flash(f"{user.email} has been flagged for review.", "success")
    return redirect(url_for("admin.accounts", view=view))


@admin_bp.route("/users/<int:user_id>/unflag", methods=["POST"])
@role_required("admin")
def unflag_user(user_id):
    user = get_manageable_user(user_id)
    user.is_flagged = False
    user.flag_reason = None
    db.session.commit()
    flash(f"The flag on {user.email} was cleared.", "success")
    return redirect(url_for("admin.accounts", view=clean(request.form.get("view"))))


# ---------------------------------------------------------------- requests
@admin_bp.route("/requests")
@role_required("admin")
def requests_list():
    status = clean(request.args.get("status")) or "all"
    query = BloodRequest.query
    if status in REQUEST_STATUSES:
        query = query.filter_by(status=status)
    else:
        status = "all"
    items = query.order_by(BloodRequest.created_at.desc()).all()
    return render_template(
        "admin/requests.html", items=items, status=status, statuses=REQUEST_STATUSES,
    )


# --------------------------------------------------------------- donations
@admin_bp.route("/donations")
@role_required("admin")
def donations():
    status = clean(request.args.get("status")) or "pending"
    query = DonationRecord.query
    if status in DONATION_STATUSES:
        query = query.filter_by(status=status)
    else:
        status = "all"
    items = query.order_by(DonationRecord.donation_date.desc()).all()
    return render_template(
        "admin/donations.html", items=items, status=status, statuses=DONATION_STATUSES,
    )


@admin_bp.route("/donations/<int:donation_id>/status", methods=["POST"])
@role_required("admin")
def set_donation_status(donation_id):
    record = db.session.get(DonationRecord, donation_id)
    if record is None:
        abort(404)

    new_status = clean(request.form.get("status"))
    if new_status not in ("verified", "rejected"):
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.donations"))

    record.status = new_status
    donor = record.donor
    date_text = record.donation_date.strftime("%d %b %Y")

    if new_status == "verified":
        record.verified_by_id = current_user.id
        record.verified_at = utcnow()
        create_notification(
            donor.user_id,
            f"Your donation on {date_text} was verified. Thank you!",
            url_for("donor.dashboard"),
        )
        # Special recognition when the donor reaches the target
        if donor.verified_donation_count == CHAMPION_TARGET:
            create_notification(
                donor.user_id,
                "Congratulations! You earned the LifeLink Champion recognition.",
                url_for("donor.dashboard"),
            )
    else:
        record.verified_by_id = None
        record.verified_at = None
        create_notification(
            donor.user_id,
            f"Your donation on {date_text} could not be verified.",
            url_for("donor.dashboard"),
        )
    db.session.commit()

    flash(f"Donation marked as {new_status}.", "success")
    return redirect(url_for("admin.donations", status=clean(request.form.get("view"))))


# --------------------------------------------------------------- homepage
@main_bp.route("/")
def index():
    database_groups = [
        row[0] for row in db.session.query(DonorProfile.blood_group)
        .distinct().order_by(DonorProfile.blood_group).all()
    ]
    blood_groups = database_groups or BLOOD_GROUPS
    return render_template(
        "index.html",
        blood_groups=blood_groups,
        indian_locations=INDIAN_LOCATIONS,
    )


# --------------------------------------------------------------- find donors
@main_bp.route("/find-donors")
@role_required("hospital", "donor")
def find_donors():
    blood_group = clean(request.args.get("blood_group"))
    city = clean(request.args.get("city"))
    area = clean(request.args.get("area"))
    request_id = clean(request.args.get("request_id"))

    try:
        distance = int(request.args.get("distance", 10))
    except (TypeError, ValueError):
        distance = 10
    if distance not in (5, 10, 25, 50):
        distance = 10

    origin = None
    try:
        lat = float(request.args.get("lat")) if request.args.get("lat") else None
        lng = float(request.args.get("lng")) if request.args.get("lng") else None
        if lat is not None and lng is not None:
            origin = (lat, lng)
    except (TypeError, ValueError):
        origin = None

    if request_id:
        blood_request = db.session.get(BloodRequest, int(request_id)) if request_id.isdigit() else None
        if blood_request:
            blood_group = blood_group or blood_request.blood_group
            city = city or blood_request.city
            area = area or blood_request.area
            if blood_request.latitude is not None and blood_request.longitude is not None:
                origin = origin or (blood_request.latitude, blood_request.longitude)

    searched = bool(blood_group)
    results = []
    if searched:
        results = find_matching_donors(
            blood_group,
            city=city,
            area=area,
            origin=origin,
            max_km=distance,
        )

    form = {
        "blood_group": blood_group,
        "city": city,
        "area": area,
        "distance": distance,
        "request_id": request_id,
        "lat": request.args.get("lat", ""),
        "lng": request.args.get("lng", ""),
    }
    database_groups = [
        row[0] for row in db.session.query(DonorProfile.blood_group)
        .distinct().order_by(DonorProfile.blood_group).all()
    ]
    return render_template(
        "hospital/find_donors.html",
        form=form,
        blood_groups=database_groups or BLOOD_GROUPS,
        indian_locations=INDIAN_LOCATIONS,
        distance_options=(5, 10, 25, 50),
        has_origin=origin is not None,
        searched=searched,
        results=results,
    )