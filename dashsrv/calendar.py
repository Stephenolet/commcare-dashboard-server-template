"""Place a report date in the project calendar: project week, month and quarter."""

from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional


def parse_date(value: Any) -> Optional[date]:
    if not value:
        return None
    text = str(value).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def period(report_date: Any, project_start: date) -> Dict[str, Any]:
    """Project week 1 starts on the project start date. Quarters count from the start month."""
    d = parse_date(report_date)
    if d is None or d < project_start:
        return {"report_date": "", "week": None, "week_start": "", "month": "", "quarter": "", "valid": False}
    week = (d - project_start).days // 7 + 1
    week_start = project_start + timedelta(days=7 * (week - 1))
    months = (d.year - project_start.year) * 12 + d.month - project_start.month
    return {"report_date": d.isoformat(), "week": week, "week_start": week_start.isoformat(),
            "month": f"{d.year}-{d.month:02d}", "quarter": f"Q{months // 3 + 1}", "valid": True}
