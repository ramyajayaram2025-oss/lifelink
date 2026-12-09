import math

from models import DonorProfile, User


def available_donor_query(blood_group):
    """Donors with this blood group who are available and in good standing."""
    return (
        DonorProfile.query
        .join(User, DonorProfile.user_id == User.id)
        .filter(
            DonorProfile.blood_group == blood_group,
            DonorProfile.is_available.is_(True),
            User.is_blocked.is_(False),
            User.is_flagged.is_(False),
            ##abcdgeverrg
        )
    )


def haversine_km(lat1, lon1, lat2, lon2):
    """Straight-line distance between two points on Earth, in kilometres."""
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    return 2 * radius * math.asin(math.sqrt(a))


def display_name(full_name):
    """Shorten a name for privacy: 'Aarav Demo' becomes 'Aarav D.'"""
    parts = full_name.split()
    if not parts:
        return "Donor"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def distance_label(km):
    if km is None:
        return "Distance unknown"
    if km < 1:
        return "Less than 1 km away"
    return f"About {round(km)} km away"


def find_matching_donors(blood_group, city="", area="", origin=None, max_km=None):
    """
    Return a list of available donors with the same blood group.

    origin is (latitude, longitude) of the search, or None.
    Only safe fields are returned: no phone, no email, no exact location.
    """
    city_text = city.lower()
    area_text = area.lower()
    results = []

    for donor in available_donor_query(blood_group).all():
        if city_text and city_text not in donor.city.lower():
            continue
        if area_text and area_text not in donor.area.lower():
            continue

        shared = (
            donor.location_consent
            and donor.latitude is not None
            and donor.longitude is not None
        )

        km = None
        if origin is not None and shared:
            km = haversine_km(origin[0], origin[1], donor.latitude, donor.longitude)

        if origin is not None and max_km is not None:
            if shared:
                if km > max_km:
                    continue
            elif not (city_text or area_text):
                # No shared location and no text to match on
                continue

        results.append({
            "name": display_name(donor.full_name),
            "blood_group": donor.blood_group,
            "area": donor.area,
            "city": donor.city,
            "distance_km": km,
            "distance_label": distance_label(km),
            "location_shared": bool(shared),
            "verified_donations": donor.verified_donation_count,
        })

    # Nearest first; donors with unknown distance go last
    results.sort(key=lambda r: (r["distance_km"] is None, r["distance_km"] or 0, r["name"]))
    return results