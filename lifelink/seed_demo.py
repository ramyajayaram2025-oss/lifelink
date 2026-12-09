from datetime import date, timedelta

from app import app
from extensions import db
from models import (
    User, DonorProfile, HospitalProfile, BloodRequest,
    DonorResponse, DonationRecord, Notification, utcnow,
)

ADMIN_EMAIL = "admin@lifelink.test"
ADMIN_PASSWORD = "Admin@12345"
DONOR_PASSWORD = "Donor@12345"
HOSPITAL_PASSWORD = "Hospital@12345"

CITY = "Bengaluru"

# Approximate area centres (fictional donors are placed near these)
AREAS = {
    "Indiranagar": (12.9784, 77.6408),
    "Koramangala": (12.9352, 77.6245),
    "Whitefield": (12.9698, 77.7500),
    "Jayanagar": (12.9250, 77.5938),
    "HSR Layout": (12.9116, 77.6474),
    "Malleshwaram": (13.0035, 77.5710),
}

# name, blood group, area, available, shares location
DONORS = [
    ("Aarav Demo", "O+", "Indiranagar", True, True),
    ("Diya Sample", "A+", "Koramangala", True, True),
    ("Kabir Test", "B+", "Whitefield", True, False),
    ("Meera Example", "O-", "Jayanagar", False, True),
    ("Rohan Demo", "AB+", "HSR Layout", True, True),
    ("Sana Sample", "O+", "Malleshwaram", True, True),
    ("Vikram Test", "A-", "Indiranagar", True, True),
    ("Ishita Demo", "B-", "Koramangala", True, False),
]

# hospital name, area, status
HOSPITALS = [
    ("Demo City General Hospital", "Indiranagar", "verified"),
    ("Sample Care Medical Centre", "Koramangala", "verified"),
    ("Test Lifeline Clinic", "Whitefield", "pending"),
]

INDIA_DEMO_DONORS = {
    "Bengaluru": [
        ("Arjun Bengaluru", "O+", "Indiranagar", 12.9784, 77.6408),
        ("Priya Bengaluru", "A+", "Koramangala", 12.9352, 77.6245),
        ("Rahul Bengaluru", "B+", "Whitefield", 12.9698, 77.7500),
    ],
    "Chennai": [
        ("Divya Chennai", "A-", "T. Nagar", 13.0418, 80.2341),
        ("Vishal Chennai", "O+", "Anna Nagar", 13.0850, 80.2101),
        ("Nisha Chennai", "AB+", "Velachery", 12.9815, 80.2180),
    ],
    "Delhi": [
        ("Ananya Delhi", "B+", "Karol Bagh", 28.6519, 77.1909),
        ("Karan Delhi", "O-", "Dwarka", 28.5921, 77.0460),
        ("Neha Delhi", "AB-", "Rohini", 28.7495, 77.0565),
    ],
    "Hyderabad": [
        ("Suresh Hyderabad", "A+", "Banjara Hills", 17.4126, 78.4482),
        ("Lakshmi Hyderabad", "O+", "Hitech City", 17.4435, 78.3772),
        ("Imran Hyderabad", "B-", "Gachibowli", 17.4401, 78.3489),
    ],
    "Kolkata": [
        ("Isha Kolkata", "AB+", "Salt Lake", 22.5867, 88.4171),
        ("Arpit Kolkata", "O+", "Park Street", 22.5540, 88.3520),
        ("Moumita Kolkata", "A-", "New Town", 22.5753, 88.4799),
    ],
    "Mumbai": [
        ("Samir Mumbai", "B+", "Andheri", 19.1136, 72.8697),
        ("Tara Mumbai", "O+", "Bandra", 19.0596, 72.8295),
        ("Asha Mumbai", "A+", "Powai", 19.1176, 72.9060),
    ],
    "Pune": [
        ("Nikhil Pune", "AB-", "Kothrud", 18.5074, 73.8077),
        ("Pooja Pune", "O-", "Hinjewadi", 18.5913, 73.7389),
        ("Vivek Pune", "B-", "Baner", 18.5590, 73.7898),
    ],
}


def make_user(email, password, role):
    user = User(email=email, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()  # gives the new user an id
    return user


def seed():
    if User.query.filter_by(email=ADMIN_EMAIL).first():
        ensure_india_demo_donors()
        print("Existing demo accounts remain unchanged.")
        return

    # Admin
    admin = make_user(ADMIN_EMAIL, ADMIN_PASSWORD, "admin")

    # Donors
    donors = []
    for i, (name, group, area, available, shares) in enumerate(DONORS, start=1):
        user = make_user(f"donor{i}@lifelink.test", DONOR_PASSWORD, "donor")
        lat, lng = AREAS[area]
        profile = DonorProfile(
            user_id=user.id,
            full_name=name,
            phone=f"+91 00000 100{i:02d}",
            blood_group=group,
            city=CITY,
            area=area,
            is_available=available,
            location_consent=shares,
            latitude=lat + i * 0.001 if shares else None,
            longitude=lng + i * 0.001 if shares else None,
            location_updated_at=utcnow() if shares else None,
        )
        db.session.add(profile)
        donors.append(profile)

   # One flagged account so the admin tools can be tested later
    flagged_user = db.session.get(User, donors[7].user_id)
    flagged_user.is_flagged = True
    flagged_user.flag_reason = "Demo: reported for testing the admin tools"

    # Hospitals
    hospitals = []
    for i, (name, area, status) in enumerate(HOSPITALS, start=1):
        user = make_user(f"hospital{i}@lifelink.test", HOSPITAL_PASSWORD, "hospital")
        profile = HospitalProfile(
            user_id=user.id,
            hospital_name=name,
            registration_number=f"DEMO-REG-{i:04d}",
            address=f"{i} Demo Road, {area}",
            city=CITY,
            area=area,
            contact_phone=f"+91 00000 200{i:02d}",
            verification_status=status,
        )
        if status == "verified":
            profile.verified_at = utcnow()
            profile.verified_by_id = admin.id
        db.session.add(profile)
        hospitals.append(profile)

    db.session.flush()

    # Emergency requests (only verified hospitals)
    note = "Demo request for training only. No real patient information."
    h1, h2 = hospitals[0], hospitals[1]
    requests_data = [
        (h1, "O+", 2, "critical", "open"),
        (h2, "A+", 1, "high", "open"),
        (h1, "B+", 3, "normal", "fulfilled"),
    ]
    blood_requests = []
    for hospital, group, units, urgency, status in requests_data:
        lat, lng = AREAS[hospital.area]
        req = BloodRequest(
            hospital_id=hospital.id,
            hospital_name=hospital.hospital_name,
            blood_group=group,
            units_required=units,
            urgency=urgency,
            address=hospital.address,
            city=hospital.city,
            area=hospital.area,
            contact_info=hospital.contact_phone,
            description=note,
            latitude=lat,
            longitude=lng,
            status=status,
        )
        db.session.add(req)
        blood_requests.append(req)

    db.session.flush()
    r1, r2, r3 = blood_requests

    # Donor responses
    db.session.add_all([
        DonorResponse(request_id=r1.id, donor_id=donors[0].id, status="accepted",
                      message="I can come this evening."),
        DonorResponse(request_id=r1.id, donor_id=donors[5].id, status="declined",
                      message="Not available today."),
        DonorResponse(request_id=r2.id, donor_id=donors[1].id, status="accepted"),
    ])

    # Donations: Aarav has 5 verified + 1 pending (tests the five-donation recognition)
    today = date.today()
    for i in range(1, 6):
        db.session.add(DonationRecord(
            donor_id=donors[0].id, hospital_id=h1.id,
            donation_date=today - timedelta(days=120 * i),
            status="verified", verified_by_id=admin.id, verified_at=utcnow(),
        ))
    db.session.add(DonationRecord(
        donor_id=donors[0].id, hospital_id=h1.id,
        donation_date=today - timedelta(days=10), status="pending",
    ))
    for i in (1, 2):
        db.session.add(DonationRecord(
            donor_id=donors[1].id, hospital_id=h2.id,
            donation_date=today - timedelta(days=100 * i),
            status="verified", verified_by_id=admin.id, verified_at=utcnow(),
        ))
    db.session.add(DonationRecord(
        donor_id=donors[2].id, hospital_id=h1.id,
        donation_date=today - timedelta(days=60),
        status="verified", verified_by_id=admin.id, verified_at=utcnow(),
    ))
    db.session.add(DonationRecord(
        donor_id=donors[4].id, hospital_id=h2.id,
        donation_date=today - timedelta(days=5), status="pending",
    ))

    # Notifications for matching donors
    db.session.add_all([
        Notification(user_id=donors[0].user_id, request_id=r1.id,
                     message="Urgent: O+ blood needed at Demo City General Hospital."),
        Notification(user_id=donors[5].user_id, request_id=r1.id, is_read=True,
                     message="Urgent: O+ blood needed at Demo City General Hospital."),
        Notification(user_id=donors[1].user_id, request_id=r2.id,
                     message="A+ blood needed at Sample Care Medical Centre."),
    ])

    db.session.commit()
    ensure_india_demo_donors()

    print("Demo data added.")
    print("Users:", User.query.count(), "| Donors:", DonorProfile.query.count(),
          "| Hospitals:", HospitalProfile.query.count())
    print("Requests:", BloodRequest.query.count(), "| Responses:", DonorResponse.query.count(),
          "| Donations:", DonationRecord.query.count(), "| Notifications:", Notification.query.count())
    print("Aarav verified donations:", donors[0].verified_donation_count, "(pending one not counted)")
    print("Stored password hash starts with:", admin.password_hash[:20], "...")


def ensure_india_demo_donors():
    """Create a missing Indian demo donor for every city, area and blood group."""
    created = 0
    for city, rows in INDIA_DEMO_DONORS.items():
        for index, (name, blood_group, area, lat, lng) in enumerate(rows, start=1):
            email = f"demo.{city.lower().replace(' ', '')}.{area.lower().replace(' ', '').replace('.', '')}@lifelink.test"
            user = User.query.filter_by(email=email).first()
            if user:
                continue

            user = make_user(email, DONOR_PASSWORD, "donor")
            db.session.add(DonorProfile(
                user_id=user.id,
                full_name=name,
                phone=f"+91 90000 {city.__len__():02d}{index:02d}",
                blood_group=blood_group,
                city=city,
                area=area,
                is_available=True,
                location_consent=True,
                latitude=lat,
                longitude=lng,
                location_updated_at=utcnow(),
            ))
            created += 1

    db.session.commit()
    print(f"India demo donors added: {created}")


with app.app_context():
    seed()
    ensure_india_demo_donors()