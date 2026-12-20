"""hirist: single-tab bot (selectors are best-effort; adjust if the site changes)."""
from urllib.parse import quote

from portal_base import run_portal

SPEC = {
    "name": "hirist",
    "base": "https://www.hirist.tech",
    "search_url": lambda t: "https://www.hirist.tech/search/" + quote(t) + "?remote=true",
    "filter_param": "remote=true",
    "filter_clicks": ["label:has-text('Work From Home')", "label:has-text('Remote')",
                      "button:has-text('Work From Home')", "button:has-text('Remote')"],
    "link_sel": "a[href*='/j/']",
    "id_re": r"/j/([\w-]+)",
    "apply_sel": "button:has-text('Apply'), a:has-text('Apply')",
}


def run(ctx, cfg):
    run_portal(ctx, cfg, SPEC)
