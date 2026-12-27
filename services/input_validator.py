from datetime import date, time, timedelta
from services.time_utils import (
    date_to_day_code,
    get_institution_today,
    parse_date_str,
    parse_time_str,
)


def validate_disruption_input(
    parsed_payload: dict,
    resolution: dict,
    confirmed_date_str: str | None = None,
    tz_name: str = "Asia/Kolkata",
) -> dict:
    """
    Validate parsed disruption fields, resolve explicit relative dates ('TODAY'/'TOMORROW'),
    and detect missing date, invalid time intervals, ambiguities, or unknown resources.
    Never invents a date if none was provided or confirmed.
    """
    errors = []
    clarifications = []

    if parsed_payload.get("clarification_needed") and parsed_payload.get("clarification_reason"):
        clarifications.append(parsed_payload["clarification_reason"])

    if resolution.get("has_unknown"):
        errors.append(
            f"Unknown resource(s): {', '.join(resolution['unknown_names'])}. Please check configured teachers and rooms."
        )

    if resolution.get("has_ambiguity"):
        for amb in resolution["ambiguities"]:
            clarifications.append(amb["reason"])

    # Time interval validation
    start_t = parse_time_str(parsed_payload.get("start_time"))
    end_t = parse_time_str(parsed_payload.get("end_time"))
    if start_t is None or end_t is None:
        clarifications.append("Please specify a valid start and end time (or full-day leave).")
    elif start_t >= end_t:
        errors.append(
            f"Invalid time interval: start time ({start_t.strftime('%H:%M')}) must be before end time ({end_t.strftime('%H:%M')})."
        )

    # Date resolution (explicit confirmation or explicit keyword only)
    target_date: date | None = None
    day_code: str | None = parsed_payload.get("day")

    if confirmed_date_str:
        target_date = parse_date_str(confirmed_date_str)
        if target_date is None:
            errors.append(f"Invalid confirmed date format: '{confirmed_date_str}'. Use YYYY-MM-DD.")
        else:
            day_code = date_to_day_code(target_date)
    else:
        raw_date = parsed_payload.get("date")
        if raw_date == "TODAY":
            target_date = get_institution_today(tz_name)
            day_code = date_to_day_code(target_date)
        elif raw_date == "TOMORROW":
            target_date = get_institution_today(tz_name) + timedelta(days=1)
            day_code = date_to_day_code(target_date)
        elif raw_date:
            target_date = parse_date_str(raw_date)
            if target_date is None:
                errors.append(f"Invalid date '{raw_date}'.")
            else:
                day_code = date_to_day_code(target_date)

    date_missing = target_date is None
    if date_missing:
        clarifications.append("Applicable date is missing. Please confirm the disruption date.")

    return {
        "is_valid": len(errors) == 0 and len(clarifications) == 0,
        "errors": errors,
        "clarifications": clarifications,
        "date_missing": date_missing,
        "target_date": target_date,
        "day_of_week": day_code,
        "start_time": start_t,
        "end_time": end_t,
    }
