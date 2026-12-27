import re
from datetime import time
from services.ai_service import extract_disruption_with_gemini
from services.time_utils import (
    DAY_MAP,
    INSTITUTION_DAY_END,
    INSTITUTION_DAY_START,
    parse_date_str,
    parse_time_str,
)


def _normalize_text(text: str) -> str:
    # Handle common informal abbreviations and spelling variants
    cleaned = text.strip()
    replacements = [
        (r"\bnot\s+avail\b", "unavailable"),
        (r"\bunavail\b", "unavailable"),
        (r"\bunavailble\b", "unavailable"),
        (r"\bunavaialble\b", "unavailable"),
        (r"\babscent\b", "absent"),
        (r"\bleav\b", "leave"),
        (r"\bwon't\s+be\s+available\b", "unavailable"),
        (r"\bwill\s+not\s+be\s+available\b", "unavailable"),
        (r"\bcant\b", "cannot"),
        (r"\bcan't\b", "cannot"),
        (r"\btmrw\b", "tomorrow"),
        (r"\blaboratory\b", "lab"),
    ]
    for pattern, repl in replacements:
        cleaned = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)
    return cleaned


def deterministic_parse_disruption(
    raw_text: str,
    known_teachers: list[str],
    known_rooms: list[str],
) -> dict:
    """
    Deterministic rule-based parser for natural-language disruption requests.
    Works offline without any AI API key.
    """
    normalized = _normalize_text(raw_text)
    lower = normalized.lower()

    # 1. Detect resource names (teachers and rooms/labs)
    matched_teachers = []
    for t_name in known_teachers:
        if re.search(rf"\b{re.escape(t_name.lower())}\b", lower):
            matched_teachers.append(t_name)

    matched_rooms = []
    for r_name in known_rooms:
        if re.search(rf"\b{re.escape(r_name.lower())}\b", lower):
            matched_rooms.append(r_name)

    # Generic lab mention without specific lab name (e.g. "The laboratory is closed today")
    generic_lab_mention = bool(re.search(r"\bthe\s+lab\b|\blab\b", lower)) and not matched_rooms
    generic_room_mention = bool(re.search(r"\broom\s+\w+\b", lower)) and not matched_rooms

    # Extract explicit unknown room token if e.g. "Room 999 is unavailable"
    unknown_room_match = re.search(r"\b(?:room|lab)\s+([a-z0-9\-]+)\b", lower)

    # Determine resource_type and resource_names
    resource_names = []
    resource_type = "UNKNOWN"
    if matched_teachers and matched_rooms:
        resource_type = "MULTIPLE"
        resource_names = matched_teachers + matched_rooms
    elif len(matched_teachers) > 1:
        resource_type = "MULTIPLE"
        resource_names = matched_teachers
    elif len(matched_rooms) > 1:
        resource_type = "MULTIPLE"
        resource_names = matched_rooms
    elif len(matched_teachers) == 1:
        resource_type = "TEACHER"
        resource_names = matched_teachers
    elif len(matched_rooms) == 1:
        resource_name = matched_rooms[0]
        resource_type = "LAB" if "lab" in resource_name.lower() else "ROOM"
        resource_names = matched_rooms
    elif generic_lab_mention:
        resource_type = "LAB"
        resource_names = ["lab"]
    elif generic_room_mention and unknown_room_match:
        resource_type = "ROOM"
        resource_names = [unknown_room_match.group(1)]
    else:
        # Try to extract capitalized name or "X sir/madam/prof"
        m_person = re.search(r"\b([A-Za-z]+)\s+(?:sir|madam|ma'am|mam|prof|professor)\b", normalized, re.IGNORECASE)
        if m_person:
            resource_type = "TEACHER"
            resource_names = [m_person.group(1)]

    # 2. Detect date / day
    detected_date = None
    detected_day = None
    date_keyword = None

    m_iso = re.search(r"\b(\d{4}-\d{2}-\d{2}|\d{2}[-/]\d{2}[-/]\d{4})\b", normalized)
    if m_iso:
        parsed_d = parse_date_str(m_iso.group(1))
        if parsed_d:
            detected_date = parsed_d.isoformat()
    elif re.search(r"\btoday\b", lower):
        date_keyword = "TODAY"
    elif re.search(r"\btomorrow\b", lower):
        date_keyword = "TOMORROW"

    for day_word, day_code in DAY_MAP.items():
        if re.search(rf"\b{day_word}\b", lower):
            detected_day = day_code
            break

    # 3. Detect time interval
    start_time_str = None
    end_time_str = None
    is_full_day = False
    time_parse_error = None

    # Pattern A: "from X to Y" or "between X and Y" or "X - Y" or "X to Y"
    m_range = re.search(
        r"(?:from|between)?\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\s*(?:to|and|-|–)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
        lower,
    )
    # Pattern B: "after X" / "from X onwards"
    m_after = re.search(
        r"(?:after|from)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)(?:\s+onwards?)?",
        lower,
    )
    # Pattern C: "before X"
    m_before = re.search(
        r"before\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)",
        lower,
    )

    if m_range:
        t1 = parse_time_str(m_range.group(1))
        t2 = parse_time_str(m_range.group(2))
        if t1 and t2:
            if t1 >= t2:
                time_parse_error = f"Invalid time interval: {t1.strftime('%H:%M')} is not before {t2.strftime('%H:%M')}."
            else:
                start_time_str = t1.strftime("%H:%M")
                end_time_str = t2.strftime("%H:%M")
        else:
            time_parse_error = "Could not parse the specified time range."
    elif m_after:
        t1 = parse_time_str(m_after.group(1))
        if t1:
            start_time_str = t1.strftime("%H:%M")
            end_time_str = INSTITUTION_DAY_END.strftime("%H:%M")
        else:
            time_parse_error = "Could not parse the 'after' time."
    elif m_before:
        t2 = parse_time_str(m_before.group(1))
        if t2:
            start_time_str = INSTITUTION_DAY_START.strftime("%H:%M")
            end_time_str = t2.strftime("%H:%M")
        else:
            time_parse_error = "Could not parse the 'before' time."
    elif re.search(r"\b(full\s+day|all\s+day|whole\s+day|absent|on\s+leave|closed|unavailable)\b", lower):
        # Check if there was a numeric time token that failed to parse
        if re.search(r"\b\d{1,2}:\d{2}\b|\b\d{1,2}\s*(?:am|pm)\b", lower):
            time_parse_error = "Time expression was present but could not be interpreted unambiguously."
        else:
            is_full_day = True
            start_time_str = INSTITUTION_DAY_START.strftime("%H:%M")
            end_time_str = INSTITUTION_DAY_END.strftime("%H:%M")

    # 4. Determine category
    if resource_type == "MULTIPLE":
        category = "MULTIPLE_RESOURCES"
    elif resource_type == "TEACHER":
        if is_full_day:
            category = "TEACHER_FULL_DAY"
        elif m_after and not m_range:
            category = "TEACHER_UNAVAILABLE_AFTER"
        else:
            category = "TEACHER_UNAVAILABLE_INTERVAL"
    elif resource_type == "LAB":
        category = "LAB_UNAVAILABLE"
    elif resource_type == "ROOM":
        category = "ROOM_UNAVAILABLE"
    else:
        category = "UNKNOWN"

    clarification_needed = False
    clarification_reasons = []
    if time_parse_error:
        clarification_needed = True
        clarification_reasons.append(time_parse_error)
    if resource_type == "UNKNOWN" or not resource_names:
        clarification_needed = True
        clarification_reasons.append("Could not identify the affected teacher, room, or laboratory.")

    return {
        "resource_type": resource_type,
        "resource_names": resource_names,
        "disruption_category": category,
        "date": detected_date or date_keyword,
        "day": detected_day,
        "start_time": start_time_str,
        "end_time": end_time_str,
        "is_full_day": is_full_day,
        "confidence": 0.85 if not clarification_needed else 0.4,
        "clarification_needed": clarification_needed,
        "clarification_reason": "; ".join(clarification_reasons) if clarification_reasons else None,
    }


def parse_disruption_text(
    raw_text: str,
    known_teachers: list[str],
    known_rooms: list[str],
    api_key: str | None = None,
    model_name: str | None = None,
) -> tuple[dict, str]:
    """
    Parse disruption description using Gemini if configured, otherwise deterministic fallback.
    Returns (parsed_payload, source_mode).
    """
    gemini_result = extract_disruption_with_gemini(
        raw_text=raw_text,
        known_teachers=known_teachers,
        known_rooms=known_rooms,
        api_key=api_key,
        model_name=model_name,
    )
    if gemini_result is not None:
        return gemini_result, "GEMINI"

    fallback_result = deterministic_parse_disruption(
        raw_text=raw_text,
        known_teachers=known_teachers,
        known_rooms=known_rooms,
    )
    return fallback_result, "DETERMINISTIC_FALLBACK"
