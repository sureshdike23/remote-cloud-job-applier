"""Scans public remote-job feeds and official company boards (no browser, stdlib only).
Saves matches as status 'direct_career_link_found' - it does NOT apply; you apply via the link."""
import json
import re
import ssl
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

from common import already_processed, record, remote_verdict, title_matches

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
      "Accept": "application/json, application/rss+xml, application/xml, text/xml, */*"}
STATS = {}  # source -> {"seen": n, "title_skipped": n, "geo_skipped": n, "not_remote": n, "matched": n}
GEO_OK = re.compile(r"india|anywhere|worldwide|world wide|global|apac|asia|remote\s*-?\s*(any|all)", re.I)
MAX_PER_SOURCE = 25

# Anti-scam: a link is only saved if its host is on this allow-list (aggregator or official domain).
OFFICIAL_HOSTS = (
    "remotive.com", "remoteok.com", "remoteok.io", "weworkremotely.com",
    "greenhouse.io", "lever.co",
    "gitlab.com", "canonical.com", "ubuntu.com", "atlassian.com", "automattic.com",
    "postman.com",
    # new sources + standard ATS hosts their apply links point to
    "himalayas.app", "japan-dev.com", "micro1.ai", "jobs.micro1.ai",
    "ashbyhq.com", "workable.com", "breezy.hr",
)

# (display name, system, board token, official domains of that company)
COMPANY_BOARDS = [
    ("GitLab", "greenhouse", "gitlab", ("gitlab.com", "greenhouse.io")),
    ("Canonical", "greenhouse", "canonical", ("canonical.com", "ubuntu.com", "greenhouse.io")),
    ("Atlassian", "lever", "atlassian", ("atlassian.com", "lever.co")),
    ("Automattic", "lever", "automattic", ("automattic.com", "lever.co")),
    ("Postman", "greenhouse", "postman", ("postman.com", "greenhouse.io")),
]


def _ssl_context():
    """Verified context from certifi's CA bundle; if certifi is missing, fall back to an
    UNVERIFIED context (no certificate checking) and warn once."""
    global _WARNED
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        if not _WARNED:
            print("   [warning] certifi not installed (pip install certifi) - "
                  "using UNVERIFIED SSL; HTTPS certificates are NOT being checked.")
            _WARNED = True
        return ssl._create_unverified_context()


_WARNED = False


def _get(url, as_json=True):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25, context=_ssl_context()) as r:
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
    st = STATS.setdefault(source, dict(seen=0, title_skipped=0, geo_skipped=0, not_remote=0, matched=0))
    st["seen"] += 1
    if len(found) >= MAX_PER_SOURCE:
        return
    if not title_matches(title, cfg):
        st["title_skipped"] += 1
        return
    if not GEO_OK.search(location or ""):
        st["geo_skipped"] += 1
        return
    # these feeds list remote jobs only; still reject explicit hybrid / on-site / relocation wording
    if not remote_verdict(f"{location} {title}", cfg, filter_active=True)[0]:
        st["not_remote"] += 1
        return
    if not host_ok(url, allowed):
        print(f"   [anti-scam] ignored link outside official domains: {url[:80]}")
        return
    if already_processed(source, job_id, url):
        return
    record(source, job_id, title, company, url, "direct_career_link_found")
    st["matched"] += 1
    found.append(url)


def _remotive(cfg):
    found, seen = [], set()
    for q in ("", "cloud", "devops", "sre", "aws", "azure", "gcp"):
        url = "https://remotive.com/api/remote-jobs" + (f"?search={q}" if q else "")
        for j in _get(url).get("jobs", []):
            if j["id"] in seen:
                continue
            seen.add(j["id"])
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
    found, seen = [], set()
    for feed in ("https://weworkremotely.com/remote-jobs.rss",
                 "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss"):
        root = ET.fromstring(_get(feed, as_json=False))
        for it in root.iter("item"):
            raw = (it.findtext("title") or "")
            company, _, title = raw.partition(": ")
            region = it.findtext("region") or it.findtext("{*}region") or "Anywhere in the World"
            link = it.findtext("link") or ""
            key = it.findtext("guid") or link
            if key in seen:
                continue
            seen.add(key)
            _keep("weworkremotely", key, title or raw, company, link,
                  region, cfg, OFFICIAL_HOSTS, found)
    return found


# ---------- generic helpers for sources that only expose HTML / embedded JSON ----------
def _html(url):
    return _get(url, as_json=False).decode("utf-8", "replace")


def _embedded_json(html):
    """All JSON blobs embedded in a page: __NEXT_DATA__ and application/ld+json."""
    out = []
    for m in re.finditer(r'<script[^>]*(?:id="__NEXT_DATA__"|type="application/ld\+json")[^>]*>(.*?)</script>',
                         html, re.S | re.I):
        try:
            out.append(json.loads(m.group(1)))
        except Exception:
            pass
    return out


def _walk(obj):
    """Yield every dict nested anywhere in a JSON structure."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _pick(d, *keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, (str, int)) and str(v).strip():
            return str(v).strip()
        if isinstance(v, dict) and isinstance(v.get("name"), str):
            return v["name"]
    return ""


def _blob(d):
    """Lower-cased text of a whole job dict (keys + values), underscores/dashes as spaces."""
    return re.sub(r"[_\-]+", " ", json.dumps(d, ensure_ascii=False).lower())


# ---------- Himalayas ----------
def _himalayas(cfg):
    found = []
    jobs = []
    try:
        jobs = _get("https://himalayas.app/jobs/api?limit=100").get("jobs", [])
    except Exception as e:
        print(f"   [Himalayas] API failed ({str(e)[:50]}), trying RSS fallback")
    if jobs:
        for j in jobs:
            restr = j.get("locationRestrictions") or []
            if isinstance(restr, str):
                restr = [restr]
            joined = " ".join(map(str, restr))
            # empty = worldwide; otherwise must name India / Anywhere / Remote
            loc = "Worldwide" if (not restr or re.search(r"remote|worldwide|anywhere", joined, re.I)) else joined
            page_url = j.get("guid") or j.get("url") or ""
            link = j.get("applicationLink") or ""
            url = link if host_ok(link) else page_url  # prefer direct apply link if on an allowed host
            _keep("himalayas", j.get("guid") or link or j.get("title"), j.get("title", ""),
                  j.get("companyName", ""), url, loc, cfg, OFFICIAL_HOSTS, found)
        return found
    root = ET.fromstring(_get("https://himalayas.app/jobs/rss", as_json=False))
    for it in root.iter("item"):
        link = it.findtext("link") or ""
        restr = next((e.text for e in it if "restriction" in e.tag.lower() and e.text), "")
        company = next((e.text for e in it if "company" in e.tag.lower() and e.text), "")
        loc = restr if restr and not re.search(r"remote|worldwide", restr, re.I) else "Worldwide"
        _keep("himalayas", it.findtext("guid") or link, it.findtext("title") or "", company,
              link, loc, cfg, OFFICIAL_HOSTS, found)
    return found


# ---------- Japan Dev ----------
def _japandev_ok(blob):
    """Strict: Full/Worldwide remote + open to overseas applicants + Japanese not required."""
    worldwide = "worldwide" in blob or "anywhere" in blob
    if "no remote" in blob or "partial remote" in blob or "hybrid" in blob:
        return False
    if not ("full remote" in blob or worldwide):
        return False
    if ("residents only" in blob or "japan only" in blob or "japan residents" in blob) and not worldwide:
        return False
    if not (worldwide or "apply from abroad" in blob or "overseas" in blob):
        return False
    m = re.search(r"japanese (?:level|required|language)[^a-z]{0,6}([a-z0-9 ]{0,40})", blob)
    if not m:
        return False  # cannot confirm Japanese is not required -> skip
    lvl = m.group(1)
    if re.search(r"not required|none|no japanese|not needed|nice to have|basic", lvl):
        return True
    return False  # fluent / business / native / N1-N3 / required


def _japandev(cfg):
    found = []
    pages = []
    try:
        html = _html("https://japan-dev.com/jobs")
        pages = _embedded_json(html)
    except Exception as e:
        print(f"   [JapanDev] page failed ({str(e)[:50]})")
    if not pages:
        try:  # JSON endpoint, if the site exposes one
            pages = [_get("https://japan-dev.com/api/v1/jobs")]
        except Exception:
            pass
    seen = set()
    for d in (x for p in pages for x in _walk(p)):
        title = _pick(d, "title", "job_title", "name")
        company = _pick(d, "company_name", "company", "companyName")
        if not title or not company:
            continue
        link = _pick(d, "apply_url", "applicationLink", "url", "job_url", "permalink")
        slug, cslug = _pick(d, "slug"), _pick(d.get("company") if isinstance(d.get("company"), dict) else {}, "slug")
        if not link and slug:
            link = f"/jobs/{cslug}/{slug}" if cslug else f"/jobs/{slug}"
        if not link:
            continue
        link = urljoin("https://japan-dev.com/", link)
        if link in seen:
            continue
        seen.add(link)
        st = STATS.setdefault("japandev", dict(seen=0, title_skipped=0, geo_skipped=0, not_remote=0, matched=0))
        if not title_matches(title, cfg):
            st["seen"] += 1
            st["title_skipped"] += 1
            continue
        if not _japandev_ok(_blob(d)):
            st["seen"] += 1
            st["not_remote"] += 1  # not full-remote / not abroad-friendly / Japanese required
            continue
        _keep("japandev", _pick(d, "id") or link, title, company, link, "Worldwide", cfg, OFFICIAL_HOSTS, found)
    return found


# ---------- micro1 ----------
def _micro1(cfg):
    found, seen = [], set()
    for base in ("https://www.micro1.ai/", "https://jobs.micro1.ai/"):
        try:
            html = _html(base)
        except Exception as e:
            print(f"   [micro1] {base} failed ({str(e)[:50]})")
            continue
        cands = []  # (title, link, location, text)
        for d in (x for p in _embedded_json(html) for x in _walk(p)):  # embedded JSON / JobPosting
            title = _pick(d, "title", "job_title", "name", "position")
            link = _pick(d, "url", "apply_url", "applicationLink", "job_url", "slug")
            if title and link:
                loc = d.get("jobLocationType") or d.get("location") or d.get("workMode") or ""
                cands.append((title, link, loc if isinstance(loc, str) else "", _blob(d)))
        for m in re.finditer(r'<a[^>]+href="([^"#]*(?:job|role|position|opportunit)[^"#]*)"[^>]*>(.*?)</a>',
                             html, re.S | re.I):  # HTML job cards
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()
            if 4 < len(text) < 160:
                cands.append((text[:100], m.group(1), "", text.lower()))
        for title, link, loc, blob in cands:
            url = urljoin(base, link if "/" in link or link.startswith("http") else f"/jobs/{link}")
            if url in seen:
                continue
            seen.add(url)
            if not remote_verdict(f"{loc} {blob}", cfg, filter_active=True)[0]:
                STATS.setdefault("micro1", dict(seen=0, title_skipped=0, geo_skipped=0, not_remote=0,
                                                matched=0))["not_remote"] += 1  # on-site / hybrid wording
                continue
            _keep("micro1", url, title, "micro1", url, "Worldwide", cfg, OFFICIAL_HOSTS, found)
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
                     ("WeWorkRemotely", _wwr), ("Himalayas", _himalayas),
                     ("JapanDev", _japandev), ("micro1", _micro1), ("Company boards", _company_boards)):
        try:
            n = len(fn(cfg))
            print(f"   [{name}] {n} new direct career link(s)")
        except Exception as e:
            print(f"   [{name}] failed: {str(e)[:80]}")
    print("[Global] matched vs skipped per source:")
    for src, st in STATS.items():
        print(f"   {src:15} seen={st['seen']:4} matched={st['matched']:3} skipped_title={st['title_skipped']:4} "
              f"skipped_geo={st['geo_skipped']:3} skipped_not_remote={st['not_remote']:3}")
