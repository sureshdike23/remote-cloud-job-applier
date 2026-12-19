"""Shared helpers: config, tracking CSV, delays, remote-only filter."""
import csv
import os
import re
import random
import time
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "applied_jobs.csv"
FIELDS = ["timestamp", "portal", "job_id", "job_title", "company", "job_url", "status"]

load_dotenv(ROOT / ".env")


def load_config():
    if not (ROOT / "config.yaml").exists():
        raise SystemExit("config.yaml not found. Run:  cp config.example.yaml config.yaml  "
                         "then edit it with your own details (see README Step 2).")
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes")


def settings():
    return {
        "auto_submit": env_bool("AUTO_SUBMIT", False),
        "max_daily": int(os.getenv("MAX_DAILY_APPLICATIONS", "25")),
        "min_delay": float(os.getenv("MIN_DELAY", "5")),
        "max_delay": float(os.getenv("MAX_DELAY", "15")),
    }


def human_delay(s=None):
    s = s or settings()
    time.sleep(random.uniform(s["min_delay"], s["max_delay"]))


# ---------- tracking ----------
def _ensure_csv():
    CSV_PATH.parent.mkdir(exist_ok=True)
    if not CSV_PATH.exists():
        with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(FIELDS)


def read_rows():
    _ensure_csv()
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def already_processed(portal, job_id, url):
    for r in read_rows():
        if r["portal"] == portal and (r["job_id"] == str(job_id) or r["job_url"] == url):
            return True
    return False


def record(portal, job_id, title, company, url, status):
    _ensure_csv()
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(
            [datetime.now().isoformat(timespec="seconds"), portal, job_id, title, company, url, status]
        )


def applied_today():
    today = datetime.now().date().isoformat()
    return sum(
        1 for r in read_rows()
        if r["timestamp"].startswith(today) and r["status"] in ("applied", "filled_awaiting_submit")
    )


# ---------- filters ----------
ROLE_RE = re.compile(
    r"\b(engineer|engineers|architect|architects|lead|leads|manager|managers|consultant|"
    r"consultants|devops|ai|operation|operations|sre)\b")


def title_matches(title, cfg=None):
    """'cloud' + any role word anywhere in the title (e.g. 'Cloud & AI Lead')."""
    t = title.lower()
    if re.search(r"\bcloud\b", t) and ROLE_RE.search(t):
        return True
    return bool(cfg) and any(k in t for k in cfg.get("title_keywords", []))


_SAFE_PHRASES = re.compile(
    r"hybrid[\s-]*(cloud|infrastructure|environments?|it|architecture|network(ing)?|"
    r"deployments?|multi[\s-]*cloud|workloads?|storage|solutions?)"
    r"|multi[\s-]*cloud[\s/,-]*hybrid"
    r"|\b(no|not|non|without|never)[\s-]+(a[\s-]+)?(hybrid|on-?\s?site|work from office)")


def remote_verdict(text, cfg):
    """(ok, reason). Ignores tech phrases like 'hybrid cloud' and negations like 'no hybrid'."""
    t = _SAFE_PHRASES.sub(" ", (text or "").lower())
    if not t.strip():
        return False, "no job header/description text found"
    for k in cfg["reject_keywords"]:
        if k in t:
            return False, f"found '{k}' in job header/description"
    if not any(k in t for k in cfg["remote_keywords"]):
        return False, "no 'remote' / 'work from home' tag in job header/description"
    return True, "remote"


def is_remote_only(text, cfg):
    return remote_verdict(text, cfg)[0]


def scoped_text(page, selectors):
    """Text of the first match of each selector (header + description), never the whole page."""
    parts = []
    for sel in selectors:
        try:
            loc = page.locator(sel)
            if loc.count():
                parts.append(loc.first.inner_text())
        except Exception:
            pass
    return "\n".join(parts)
