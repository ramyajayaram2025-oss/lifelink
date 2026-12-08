from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import BLOOD_GROUPS, DonorProfile, User
from validators import (
    clean, validate_blood_group, validate_email, validate_name,
    validate_password, validate_phone, validate_place,
)

auth_bp = Blueprint("auth", __name__)


def home_for(user):
    """Where each kind of account lands after logging in."""
    if user.role == "donor":
        return url_for("donor.dashboard")
    return url_for("main.index")


@auth_bp.route("/donor/register", methods=["GET", "POST"])
def donor_register():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))

    if request.method == "GET":
        return render_template(
            "auth/donor_register.html",
            form={"is_available": True}, blood_groups=BLOOD_GROUPS,
        )

    # --- POST: read and check the form ---
    form = {
        "full_name": clean(request.form.get("full_name")),
        "email": clean(request.form.get("email")).lower(),
        "phone": clean(request.form.get("phone")),
        "blood_group": clean(request.form.get("blood_group")),
        "city": clean(request.form.get("city")),
        "area": clean(request.form.get("area")),
        "is_available": request.form.get("is_available") == "on",
    }
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")
    adult = request.form.get("confirm_adult") == "on"

    checks = [
        validate_name(form["full_name"], "Full name"),
        validate_email(form["email"]),
        validate_phone(form["phone"]),
        validate_blood_group(form["blood_group"]),
        validate_place(form["city"], "City"),
        validate_place(form["area"], "Area"),
        validate_password(password),
    ]
    errors = [message for message in checks if message]

    if password != confirm:
        errors.append("Passwords do not match.")
    if not adult:
        errors.append("Please confirm that you are 18 or older.")
    if not errors and User.query.filter_by(email=form["email"]).first():
        errors.append("An account with this email already exists.")

    if errors:
        for message in errors:
            flash(message, "danger")
        return render_template(
            "auth/donor_register.html", form=form, blood_groups=BLOOD_GROUPS,
        )

    # --- Everything is valid: save the account ---
    user = User(email=form["email"], role="donor")
    user.set_password(password)  # stores only the hash
    try:
        db.session.add(user)
        db.session.flush()
        db.session.add(DonorProfile(
            user_id=user.id,
            full_name=form["full_name"],
            phone=form["phone"],
            blood_group=form["blood_group"],
            city=form["city"],
            area=form["area"],
            is_available=form["is_available"],
        ))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("An account with this email already exists.", "danger")
        return render_template(
            "auth/donor_register.html", form=form, blood_groups=BLOOD_GROUPS,
        )

    login_user(user)
    flash("Welcome to LifeLink! Your donor account is ready.", "success")
    return redirect(url_for("donor.dashboard"))


@auth_bp.route("/donor/login", methods=["GET", "POST"])
def donor_login():
    if current_user.is_authenticated:
        return redirect(home_for(current_user))

    email = ""
    if request.method == "POST":
        email = clean(request.form.get("email")).lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
        elif user.role != "donor":
            flash("This login is for donors only. Hospitals and administrators use their own login pages.", "danger")
        elif not user.is_active:
            flash("This account has been blocked. Please contact LifeLink support.", "danger")
        else:
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("donor.dashboard"))

    return render_template("auth/donor_login.html", email=email)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("main.index"))