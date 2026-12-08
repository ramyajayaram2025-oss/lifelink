from functools import wraps

from flask import abort, flash, redirect, url_for
from flask_login import current_user

LOGIN_PAGES = {
    "donor": "auth.donor_login",
    "hospital": "hospital.login",
    "admin": "admin.login",
}


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to continue.", "danger")
                page = LOGIN_PAGES.get(roles[0], "auth.donor_login")
                return redirect(url_for(page))
            if current_user.role not in roles:
                abort(403)  # logged in, but the wrong kind of account
            return view(*args, **kwargs)
        return wrapped
    return decorator