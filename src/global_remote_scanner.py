"""Scans public remote-job feeds and official company boards (no browser, stdlib only).
Saves matches as status 'direct_career_link_found' - it does NOT apply; you apply via the link."""
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

from common import already_processed, record, remote_verdict, title_matches

UA = {"User-Agent": "Mozilla/5.0 (job-link-scanner)"}
GEO_OK = re.compile(r"india|anywhere|worldwide|world wide|global|apac|asia|remote\s*-?\s*(any|all)", re.I)
MAX_PER_SOURCE = 25

# Anti-scam: a link is only saved if its host is on this allow-list (aggregator or official domain).
OFFICIAL_HOSTS = (
    "remotive.com", "remoteok.com", "remoteok.io", "weworkremotely.com",
    "greenhouse.io", "lever.co",
    "gitlab.com", "canonical.com", "ubuntu.com", "atlassian.com", "automattic.com",
    "postman.com",
)

# (display name, system, board token, official domains of that company)
COMPANY_BOARDS = [
    ("GitLab", "greenhouse", "gitlab", ("gitlab.com", "greenhouse.io")),
    ("Canonical", "greenhouse", "canonical", ("canonical.com", "ubuntu.com", "greenhouse.io")),
    ("Atlassian", "lever", "atlassian", ("atlassian.com", "lever.co")),
    ("Automattic", "lever", "automattic", ("automattic.com", "lever.co")),
    ("Postman", "greenhouse", "postman", ("postman.com", "greenhouse.io")),
]


def _get(url, as_json=True):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    return json.loads(raw) if as_json else raw


def host_ok(url, allowed=OFFICIAL_HOSTS):
    try:
        u = urlparse(url)
        h = (u.hostname or "").lower()
        return u.scheme == "https" and any(h == d or h.endswith("." + d) for d in allowed)
    except Exception:
        return False


def _keep(source, job_id, title, company, url, location, cfg, allowed, found):
    if len(found) >= MAX_PER_SOURCE:
        return
    if not title_matches(title, cfg):
        return
    if not GEO_OK.search(location or ""):
        return
    if not remote_verdict(f"remote {location} {title}", cfg)[0]:
        return  # hybrid / onsite words
    if not host_ok(url, allowed):
        print(f"   [anti-scam] ignored link outside official domains: {url[:80]}")
        return
    if already_processed(source, job_id, url):
        return
    record(source, job_id, title, company, url, "direct_career_link_found")
    found.append(url)


def _remotive(cfg):
    found = []
    for q in ("cloud", "devops", "sre"):
        data = _get("https://remotive.com/api/remote-jobs?search=" + q)
        for j in data.get("jobs", []):
            _keep("remotive", j["id"], j["title"], j["company_name"], j["url"],
                  j.get("candidate_required_location", ""), cfg, OFFICIAL_HOSTS, found)
    return found


def _remoteok(cfg):
    found = []
    for j in _get("https://remoteok.com/api"):
        if not isinstance(j, dict) or "position" not in j:
            continue
        _keep("remoteok", j.get("id", j["url"]), j["position"], j.get("company", ""), j["url"],
              j.get("location") or "Worldwide", cfg, OFFICIAL_HOSTS, found)
    return found


def _wwr(cfg):
    found = []
    for feed in ("remote-devops-sysadmin-jobs", "remote-back-end-programming-jobs", "all-other-remote-jobs"):
        root = ET.fromstring(_get(f"https://weworkremotely.com/categories/{feed}.rss", as_json=False))
        for it in root.iter("item"):
            raw = (it.findtext("title") or "")
            company, _, title = raw.partition(": ")
            region = it.findtext("region") or it.findtext("{*}region") or "Anywhere in the World"
            link = it.findtext("link") or ""
            _keep("weworkremotely", it.findtext("guid") or link, title or raw, company, link,
                  region, cfg, OFFICIAL_HOSTS, found)
    return found


def _company_boards(cfg):
    total = []
    for company, system, token, domains in COMPANY_BOARDS:
        src = company.lower()
        found = []
        try:
            if system == "greenhouse":
                jobs = _get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs").get("jobs", [])
                for j in jobs:
                    _keep(src, j["id"], j["title"], company, j["absolute_url"],
                          (j.get("location") or {}).get("name", ""), cfg, domains, found)
            else:
                for j in _get(f"https://api.lever.co/v0/postings/{token}?mode=json"):
                    loc = (j.get("categories") or {}).get("location", "")
                    _keep(src, j["id"], j["text"], company, j["hostedUrl"], loc, cfg, domains, found)
        except Exception as e:
            print(f"   [{company}] board unavailable: {str(e)[:70]}")
        print(f"   [{company}] {len(found)} new link(s)")
        total += found
    return total


def run(cfg=None):
    from common import load_config
    cfg = cfg or load_config()
    print("[Global] Scanning remote feeds + official career boards...")
    for name, fn in (("Remotive", _remotive), ("RemoteOK", _remoteok),
                     ("WeWorkRemotely", _wwr), ("Company boards", _company_boards)):
        try:
            n = len(fn(cfg))
            print(f"   [{name}] {n} new direct career link(s)")
        except Exception as e:
            print(f"   [{name}] failed: {str(e)[:80]}")
