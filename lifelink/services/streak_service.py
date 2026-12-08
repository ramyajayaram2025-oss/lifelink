from datetime import date

STREAK_WINDOW_DAYS = 183   # about 6 months between donations keeps a streak alive
CHAMPION_TARGET = 5        # verified donations for special recognition


def streak_summary(profile, today=None):
    """
    Work out streaks and badges for a donor.
    ONLY verified donation records are used. Pending and rejected ones are ignored.
    """
    today = today or date.today()

    verified = [d for d in profile.donations if d.status == "verified"]
    count = len(verified)
    dates = sorted({d.donation_date for d in verified})

    # Walk through the dates: a gap of 183 days or less continues the streak
    longest = 0
    run = 0
    previous = None
    for donation_date in dates:
        if previous is not None and (donation_date - previous).days <= STREAK_WINDOW_DAYS:
            run += 1
        else:
            run = 1
        longest = max(longest, run)
        previous = donation_date

    # 'run' is now the streak that ends at the latest donation
    last_date = dates[-1] if dates else None
    if last_date is not None and (today - last_date).days <= STREAK_WINDOW_DAYS:
        current = run
    else:
        current = 0  # the streak is broken if the latest donation is too old

    badges = [
        {"key": "first_drop", "name": "First Drop", "icon": "fa-droplet",
         "description": "1 verified donation", "earned": count >= 1},
        {"key": "steady", "name": "Steady Supporter", "icon": "fa-fire",
         "description": "A streak of 2 verified donations", "earned": longest >= 2},
        {"key": "silver", "name": "Silver Hero", "icon": "fa-medal",
         "description": "3 verified donations", "earned": count >= 3},
        {"key": "champion", "name": "LifeLink Champion", "icon": "fa-trophy",
         "description": "Special recognition at 5 verified donations", "earned": count >= CHAMPION_TARGET},
    ]

    return {
        "verified": count,
        "current_streak": current,
        "longest_streak": longest,
        "last_date": last_date,
        "badges": badges,
        "champion": count >= CHAMPION_TARGET,
        "remaining": max(CHAMPION_TARGET - count, 0),
        "progress": int(min(count / CHAMPION_TARGET, 1) * 100),
    }