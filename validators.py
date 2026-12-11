import re

from models import BLOOD_GROUPS

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def clean(value):
    """Remove spaces from the start and end of text coming from a form."""
    return (value or "").strip()


def validate_name(value, label="Name"):
    if not 2 <= len(value) <= 100:
        return f"{label} must be 2 to 100 characters long."
    if not all(ch.isalpha() or ch in " .'-" for ch in value):
        return f"{label} can only contain letters, spaces, dots, apostrophes and hyphens."
    return None


def validate_email(value):
    if len(value) > 120 or not EMAIL_PATTERN.match(value):
        return "Please enter a valid email address."
    return None


def validate_phone(value):
    if not re.fullmatch(r"\+?[0-9][0-9 \-]*", value):
        return "Phone number can only contain digits, spaces, hyphens and an optional + at the start."
    digits = re.sub(r"\D", "", value)
    if not 10 <= len(digits) <= 15:
        return "Phone number must have 10 to 15 digits."
    return None


def validate_password(value):
    if len(value) < 8:
        return "Password must be at least 8 characters long."
    if len(value) > 128:
        return "Password is too long (maximum 128 characters)."
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        return "Password must contain at least one letter and one number."
    return None


def validate_blood_group(value):
    if value not in BLOOD_GROUPS:
        return "Please choose a valid blood group."
    return None


def validate_place(value, label="Place"):
    if not 2 <= len(value) <= 60:
        return f"{label} must be 2 to 60 characters long."
    if not all(ch.isalnum() or ch in " .,'-/" for ch in value):
        return f"{label} contains characters that are not allowed."
    return None
def validate_hospital_name(value):
    if not 3 <= len(value) <= 150:
        return "Hospital name must be 3 to 150 characters long."
    if not all(ch.isalnum() or ch in " .,'&()/-" for ch in value):
        return "Hospital name contains characters that are not allowed."
    return None


def validate_registration_number(value):
    if not 4 <= len(value) <= 60:
        return "Registration number must be 4 to 60 characters long."
    if not all(ch.isalnum() or ch in "-/" for ch in value):
        return "Registration number can only contain letters, numbers, hyphens and slashes."
    return None


def validate_address(value):
    if not 5 <= len(value) <= 255:
        return "Address must be 5 to 255 characters long."
    if not all(ch.isalnum() or ch in " .,'-/#&()" for ch in value):
        return "Address contains characters that are not allowed."
    return None
def validate_units(value):
    if not (value.isascii() and value.isdigit()) or not 1 <= int(value) <= 20:
        return "Units required must be a whole number from 1 to 20."
    return None


def validate_choice(value, allowed, label):
    if value not in allowed:
        return f"Please choose a valid {label}."
    return None


def validate_description(value):
    if len(value) > 500:
        return "Description must be 500 characters or fewer."
    return None

def parse_coordinates(lat_text, lng_text):
    """Return (latitude, longitude, error). Both empty means no location (no error)."""
    if not lat_text and not lng_text:
        return None, None, None
    try:
        lat = float(lat_text)
        lng = float(lng_text)
    except ValueError:
        return None, None, "Location values are not valid numbers."
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None, None, "Location values are out of range."
    return lat, lng, None

def validate_short_message(value):
    if len(value) > 255:
        return "Message must be 255 characters or fewer."
    return None

