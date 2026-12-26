"""Read form submissions from the CommCare API, or from fictional fixtures when offline.

The API key stays on the server. Only status codes are logged, never response bodies.
"""

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

log = logging.getLogger("dashboard")


class CommCareSource:
    def __init__(self, base_host: str, domain: str, username: str, api_key: str, xmlns: str,
                 max_forms: int = 5000, page_limit: int = 100):
        import requests

        self.requests = requests
        self.url = f"{base_host.rstrip('/')}/a/{domain}/api/form/v1/"
        self.headers = {"Authorization": f"ApiKey {username}:{api_key}"}
        self.xmlns, self.max_forms, self.page_limit = xmlns, max_forms, page_limit

    def forms(self, start: Optional[str] = None, end: Optional[str] = None) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"limit": self.page_limit, "xmlns": self.xmlns}
        if start:
            params["received_on_start"] = start
        if end:
            params["received_on_end"] = end
        url, out = self.url, []
        while url and len(out) < self.max_forms:
            for attempt in range(1, 4):
                r = self.requests.get(url, headers=self.headers, params=params, timeout=60)
                if r.status_code == 429 or r.status_code >= 500:
                    log.warning("CommCare status %s, retry %s", r.status_code, attempt)
                    time.sleep(10 * attempt)
                    continue
                break
            if r.status_code != 200:
                raise RuntimeError(f"CommCare returned status {r.status_code}")
            data = r.json()
            out.extend(data.get("objects", []))
            nxt = data.get("meta", {}).get("next")
            url, params = (urljoin(url, nxt), {}) if nxt else (None, {})
        return out[: self.max_forms]


class FixtureSource:
    def __init__(self, folder: Path):
        self.folder = folder

    def forms(self, start: Optional[str] = None, end: Optional[str] = None) -> List[Dict[str, Any]]:
        out = []
        for path in sorted(self.folder.glob("page-*.json")):
            out.extend(json.loads(path.read_text(encoding="utf-8")).get("objects", []))
        if start:
            out = [f for f in out if f.get("received_on", "")[:10] >= start]
        if end:
            out = [f for f in out if f.get("received_on", "")[:10] <= end]
        return out
