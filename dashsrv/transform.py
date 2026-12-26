"""Turn form submissions into indicator records, totals against targets and data quality flags."""

from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Tuple

from .calendar import period

GROUPS = ["w", "g", "m", "b"]  # women, girls, men, boys


def num(value: Any) -> float:
    try:
        return float(str(value).strip() or 0)
    except ValueError:
        return 0.0


def get_path(form: Dict[str, Any], path: str) -> Any:
    node: Any = form
    for part in path.split("/"):
        node = node.get(part, {}) if isinstance(node, dict) else {}
    return node


def records_from_form(sub: Dict[str, Any], indicators: List[Dict[str, Any]], start: date) -> Tuple[Dict, List[Dict]]:
    form = sub.get("form", {})
    p = period(form.get("report_date"), start)
    meta = {"form_id": sub.get("id", ""), "site": str(form.get("site", "")).strip().lower(),
            "monitor": sub.get("metadata", {}).get("username", ""), "received_on": sub.get("received_on", ""), **p}
    rows = []
    for ind in indicators:
        node = get_path(form, ind["path"])
        if ind["type"] == "wgmb":
            parts = {g: num(node.get(g)) for g in GROUPS} if isinstance(node, dict) else {g: 0.0 for g in GROUPS}
            reported_total = num(node.get("total")) if isinstance(node, dict) and "total" in node else None
            value = sum(parts.values())
        else:
            parts, reported_total, value = {}, None, num(node)
        rows.append({**meta, "indicator": ind["code"], "value": value, **parts, "reported_total": reported_total})
    return meta, rows


def dqa_flags(subs: List[Dict], rows: List[Dict], sites: Dict[str, Any], today: date) -> List[Dict[str, str]]:
    flags = []
    seen = defaultdict(list)
    for s in subs:
        if not s["valid"]:
            flags.append({"form_id": s["form_id"], "site": s["site"], "flag": "Report date missing or before project start"})
        elif s["report_date"] > today.isoformat():
            flags.append({"form_id": s["form_id"], "site": s["site"], "flag": "Report date in the future"})
        if s["site"] not in sites:
            flags.append({"form_id": s["form_id"], "site": s["site"], "flag": "Site not in the targets file"})
        if s["valid"]:
            seen[(s["site"], s["week"])].append(s["form_id"])
    for (site, week), ids in seen.items():
        if len(ids) > 1:
            flags.append({"form_id": ", ".join(ids), "site": site, "flag": f"{len(ids)} submissions for project week {week}"})
    for r in rows:
        if r["reported_total"] is not None and abs(r["reported_total"] - r["value"]) > 0.001:
            flags.append({"form_id": r["form_id"], "site": r["site"],
                          "flag": f"{r['indicator']}: total {r['reported_total']:g} differs from the sum of groups {r['value']:g}"})
        if r["value"] < 0 or any(r.get(g, 0) < 0 for g in GROUPS):
            flags.append({"form_id": r["form_id"], "site": r["site"], "flag": f"{r['indicator']}: negative value"})
    return flags


def summarise(subs: List[Dict[str, Any]], indicators, targets, start: date, today: date) -> Dict[str, Any]:
    metas, rows = [], []
    for sub in subs:
        m, r = records_from_form(sub, indicators, start)
        metas.append(m)
        rows.extend(r)
    flags = dqa_flags(metas, rows, targets, today)

    # Count only forms with a usable date (not in the future) and a known site. For duplicate
    # submissions from one site and week, keep the latest received so totals do not double count.
    latest = {}
    for m in metas:
        if m["valid"] and m["report_date"] <= today.isoformat() and m["site"] in targets:
            key = (m["site"], m["week"])
            if key not in latest or m["received_on"] > latest[key]["received_on"]:
                latest[key] = m
    keep = {m["form_id"] for m in latest.values()}
    used = [r for r in rows if r["form_id"] in keep]

    progress = []
    for ind in indicators:
        for site, t in targets.items():
            sel = [r for r in used if r["indicator"] == ind["code"] and r["site"] == site]
            achieved = sum(r["value"] for r in sel)
            target = t.get(ind["code"], 0)
            progress.append({"indicator": ind["code"], "label": ind["label"], "sector": ind["sector"], "site": site,
                             "site_label": t.get("label", site), "achieved": achieved, "target": target,
                             "percent": round(100 * achieved / target, 1) if target else None,
                             **{g: sum(r.get(g, 0) for r in sel) for g in GROUPS}})
    weekly = defaultdict(float)
    for r in used:
        weekly[(r["week"], r["indicator"], r["site"])] += r["value"]
    return {
        "submissions": len(subs), "submissions_used": len(keep), "sites": len(targets),
        "weeks": sorted({m["week"] for m in latest.values()}),
        "progress": progress,
        "weekly": [{"week": w, "indicator": i, "site": st, "value": v} for (w, i, st), v in sorted(weekly.items())],
        "dqa": flags,
    }
