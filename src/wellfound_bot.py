"""wellfound: single-tab bot (selectors are best-effort; adjust if the site changes)."""
from urllib.parse import quote

from portal_base import run_portal

SPEC = {
    "name": "wellfound",
    "base": "https://wellfound.com",
    "search_url": lambda t: "https://wellfound.com/jobs?remote=true&query=" + quote(t),
    "filter_param": "remote=true",
    "filter_clicks": ["label:has-text('Remote')", "button:has-text('Remote')"],
    "link_sel": "a[href*='/jobs/']",
    "id_re": r"/jobs/(\d+)",
    "apply_sel": "button:has-text('Apply'), a:has-text('Apply')",
}


def run(ctx, cfg):
    run_portal(ctx, cfg, SPEC)
