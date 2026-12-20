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
_EMOJI_RE = re.compile("[^\x00-\u024f\u2010-\u2015]")  # anything outside Latin + dashes (emoji, symbols)
_PAREN_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")


def normalize_title(title):
    """lowercase, drop emojis and (parenthetical) / [bracketed] suffixes, turn / , - into spaces."""
    t = _EMOJI_RE.sub(" ", (title or "").lower())
    t = _PAREN_RE.sub(" ", t)
    t = re.sub(r"[/,\-\u2010-\u2015|:&]", " ", t)
    t = re.sub(r"[^a-z0-9+#.% ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _has_word(norm_text, kw):
    """Whole-word/phrase containment on already-normalized text (so 'sr' never matches 'users')."""
    k = normalize_title(kw)
    return bool(k) and f" {k} " in f" {norm_text} "


def title_matches(title, cfg):
    """Approve if (a) a target title is contained in the title, or
    (b) a domain keyword AND a role keyword both appear."""
    t = normalize_title(title)
    if not t:
        return False
    if any(_has_word(t, x) for x in cfg.get("target_titles", [])):
        return True
    return (any(_has_word(t, k) for k in cfg.get("domain_keywords", []))
            and any(_has_word(t, k) for k in cfg.get("role_keywords", [])))


_SAFE_PHRASES = re.compile(
    r"hybrid[\s-]*(cloud|infrastructure|environments?|it|architecture|network(ing)?|"
    r"deployments?|multi[\s-]*cloud|workloads?|storage|solutions?)"
    r"|multi[\s-]*cloud[\s/,-]*hybrid"
    r"|\b(no|not|non|without|never)[\s-]+(a[\s-]+)?(hybrid|on-?\s?site|work from office)")


def _kw_re(kw):
    parts = [re.escape(p) for p in re.split(r"[\s-]+", kw.lower().strip()) if p]
    return re.compile(r"(?<![a-z0-9])" + r"[\s-]*".join(parts) + r"(?![a-z0-9])")


def _find(text, kws):
    return next((k for k in kws if _kw_re(k).search(text)), None)


def remote_verdict(text, cfg, filter_active=False):
    """(ok, reason). filter_active=True means the portal's own Remote/WFH-only search filter
    was applied, so Remote is confirmed unless a reject_location_keyword shows up.
    Ignores tech phrases like 'hybrid cloud' and negations like 'no hybrid'."""
    t = _SAFE_PHRASES.sub(" ", (text or "").lower())
    if not t.strip() and not filter_active:
        return False, "no job header/description text found"
    rej = cfg.get("reject_location_keywords") or cfg.get("reject_keywords", [])
    hit = _find(t, rej)
    if hit:
        return False, f"found '{hit}' in job header/description"
    if filter_active:
        return True, "remote (portal Remote/WFH filter active, no on-site/hybrid wording)"
    if not _find(t, cfg.get("remote_keywords", [])):
        return False, "no 'remote' / 'work from home' tag in job header/description"
    return True, "remote"


def is_remote_only(text, cfg, filter_active=False):
    return remote_verdict(text, cfg, filter_active)[0]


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


BADGE_SEL = ["[class*='badge']", "[class*='pill']", "[class*='chip']", "[class*='-tag']", "[class*='Tag']",
             "[class*='location']", "[class*='Location']", "[class*='work-mode']", "[class*='workMode']",
             "[class*='wfh']", "[data-testid*='location']"]


def badge_text(page, selectors=None, limit=40):
    """Text of ALL location pills / badges / tags (scoped_text only takes the first match)."""
    parts = []
    for sel in selectors or BADGE_SEL:
        try:
            loc = page.locator(sel)
            for i in range(min(loc.count(), limit)):
                t = loc.nth(i).inner_text(timeout=1500).strip()
                if t and len(t) < 120:
                    parts.append(t)
        except Exception:
            pass
    return "\n".join(parts)
