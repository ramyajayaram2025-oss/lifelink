from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from models import BLOOD_GROUPS, BloodRequest
from services.matching_service import find_matching_donors
from validators import clean, parse_coordinates, validate_blood_group, validate_place

main_bp = Blueprint("main", __name__)

DISTANCE_OPTIONS = ["5", "10", "25", "50", "100"]


@main_bp.route("/")
def index():
    return render_template("index.html")


@main_bp.route("/find-donors")
def find_donors():
    # Only verified hospitals may search for donors
    if not current_user.is_authenticated:
        flash("Please log in as a verified hospital to search for donors.", "danger")
        return redirect(url_for("hospital.login"))
    if current_user.role != "hospital":
        flash("Only verified hospitals can search for donors.", "danger")
        return redirect(url_for("main.index"))
    profile = current_user.hospital_profile
    if profile is None or not profile.is_verified:
        flash("Your hospital must be verified by an administrator before you can search for donors.", "danger")
        return redirect(url_for("hospital.dashboard"))

    args = request.args
    form = {
        "blood_group": clean(args.get("blood_group")),
        "city": clean(args.get("city")),
        "area": clean(args.get("area")),
        "distance": clean(args.get("distance")) or "10",
        "lat": clean(args.get("lat")),
        "lng": clean(args.get("lng")),
        "request_id": clean(args.get("request_id")),
    }

    # Searching from one of the hospital's own requests pre-fills the form
    if form["request_id"]:
        if not (form["request_id"].isascii() and form["request_id"].isdigit()):
            abort(404)
        blood_request = db.session.get(BloodRequest, int(form["request_id"]))
        if blood_request is None or blood_request.hospital_id != profile.id:
            abort(404)
        form["blood_group"] = form["blood_group"] or blood_request.blood_group
        form["city"] = form["city"] or blood_request.city
        if not form["lat"] and blood_request.latitude is not None:
            form["lat"] = str(blood_request.latitude)
            form["lng"] = str(blood_request.longitude)

    searched = bool(form["blood_group"])
    results = []
    has_origin = False

    if searched:
        errors = [
            validate_blood_group(form["blood_group"]),
            validate_place(form["city"], "City") if form["city"] else None,
            validate_place(form["area"], "Area") if form["area"] else None,
        ]
        if form["distance"] not in DISTANCE_OPTIONS:
            errors.append("Please choose a valid distance.")
        lat, lng, coord_error = parse_coordinates(form["lat"], form["lng"])
        if coord_error:
            errors.append(coord_error)
        errors = [message for message in errors if message]

        if errors:
            for message in errors:
                flash(message, "danger")
            searched = False
        else:
            origin = (lat, lng) if lat is not None else None
            has_origin = origin is not None
            results = find_matching_donors(
                form["blood_group"], form["city"], form["area"],
                origin=origin, max_km=float(form["distance"]),
            )

    return render_template(
        "hospital/find_donors.html",
        form=form, results=results, searched=searched, has_origin=has_origin,
        blood_groups=BLOOD_GROUPS, distance_options=DISTANCE_OPTIONS,
    )