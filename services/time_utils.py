import re
from datetime import date, time, datetime
from zoneinfo import ZoneInfo


INSTITUTION_DAY_START = time(8, 0)
INSTITUTION_DAY_END = time(18, 0)

DAY_MAP = {
    "monday": "MON",
    "mon": "MON",
    "tuesday": "TUE",
    "tue": "TUE",
    "tues": "TUE",
    "wednesday": "WED",
    "wed": "WED",
    "thursday": "THU",
    "thu": "THU",
    "thur": "THU",
    "thurs": "THU",
    "friday": "FRI",
    "fri": "FRI",
    "saturday": "SAT",
    "sat": "SAT",
    "sunday": "SUN",
    "sun": "SUN",
}

WEEKDAY_INT_TO_CODE = {
    0: "MON",
    1: "TUE",
    2: "WED",
    3: "THU",
    4: "FRI",
    5: "SAT",
    6: "SUN",
}


def intervals_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """
    Half-open interval overlap: [start_a, end_a) overlaps [start_b, end_b).
    Example: [10:00, 11:00) and [11:00, 12:00) do NOT overlap.
    """
    return start_a < end_b and start_b < end_a


def interval_contains(outer_start: time, outer_end: time, inner_start: time, inner_end: time) -> bool:
    """Returns True if [inner_start, inner_end) is completely within [outer_start, outer_end)."""
    return outer_start <= inner_start and inner_end <= outer_end


def parse_time_str(value: str | None) -> time | None:
    """Parse common time formats like '11', '11:00', '11 AM', '2 PM', '14:30'."""
    if not value:
        return None
    text = value.strip().lower()
    text = re.sub(r"\s+", " ", text)

    # Handle HH:MM AM/PM or H AM/PM
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$", text)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or 0)
    meridiem = m.group(3)

    if meridiem:
        if hour < 1 or hour > 12:
            return None
        if meridiem == "pm" and hour != 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
    else:
        if hour < 0 or hour > 23:
            return None

    if minute < 0 or minute > 59:
        return None
    return time(hour, minute)


def parse_date_str(value: str | None) -> date | None:
    if not value:
        return None
    text = value.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def date_to_day_code(d: date | None) -> str | None:
    if d is None:
        return None
    return WEEKDAY_INT_TO_CODE.get(d.weekday())


def get_institution_today(tz_name: str = "Asia/Kolkata") -> date:
    return datetime.now(ZoneInfo(tz_name)).date()


def format_time_range(start_t: time, end_t: time) -> str:
    return f"{start_t.strftime('%H:%M')}–{end_t.strftime('%H:%M')}"
