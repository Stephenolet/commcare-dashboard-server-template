"""Write fictional CommCare form pages to fixtures/ for offline use of the dashboard.

Three sites report weekly for eight weeks. Four problems are planted for the data quality
panel: a second submission for one site and week, a total that does not match its groups,
a report date in the future and a site that is not in the targets file.
"""

import json
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(11)
START = date(2026, 1, 5)
XMLNS = "http://openrosa.org/formdesigner/DEMO-WEEKLY-INDICATORS"


def wgmb(scale):
    parts = {g: rng.randint(0, scale) for g in "wgmb"}
    return {**{k: str(v) for k, v in parts.items()}, "total": str(sum(parts.values()))}


def form(n, site, week, monitor):
    report = START + timedelta(days=7 * (week - 1) + rng.randint(0, 4))
    return {
        "id": f"form-{n:04d}",
        "received_on": f"{report + timedelta(days=rng.randint(0, 2))}T{rng.randint(8, 17):02d}:{rng.randint(0, 59):02d}:00Z",
        "form": {"@xmlns": XMLNS, "report_date": report.isoformat(), "site": site,
                 "indicators": {"ind_01": wgmb(60), "ind_02": wgmb(8), "ind_03": wgmb(4), "ind_04": wgmb(45),
                                "ind_05": str(rng.randint(0, 9)), "ind_06": str(rng.randint(0, 12))}},
        "metadata": {"username": monitor},
    }


def main():
    forms = []
    for week in range(1, 9):
        for k, site in enumerate(["site_a", "site_b", "site_c"], start=1):
            forms.append(form(len(forms) + 1, site, week, f"monitor{k:02d}"))
    dup = form(len(forms) + 1, "site_b", 6, "monitor02")
    dup["received_on"] = "2026-02-15T18:00:00Z"
    forms.append(dup)
    forms[4]["form"]["indicators"]["ind_01"]["total"] = "999"
    future = form(len(forms) + 1, "site_c", 8, "monitor03")
    future["form"]["report_date"] = "2027-03-01"
    forms.append(future)
    forms.append(form(len(forms) + 1, "site_x", 3, "monitor04"))

    folder = Path("fixtures")
    folder.mkdir(exist_ok=True)
    pages = [forms[i:i + 10] for i in range(0, len(forms), 10)]
    for n, chunk in enumerate(pages, start=1):
        nxt = f"?limit=10&offset={n * 10}" if n < len(pages) else None
        (folder / f"page-{n}.json").write_text(json.dumps({"meta": {"limit": 10, "next": nxt}, "objects": chunk}, indent=1),
                                               encoding="utf-8")
    print(f"Wrote {len(forms)} forms in {len(pages)} pages to fixtures/")


if __name__ == "__main__":
    main()
