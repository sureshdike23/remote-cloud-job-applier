"""instahyre: single-tab bot (selectors are best-effort; adjust if the site changes)."""
from urllib.parse import quote

from portal_base import run_portal

SPEC = {
    "name": "instahyre",
    "base": "https://www.instahyre.com",
    "search_url": lambda t: "https://www.instahyre.com/search-jobs/?q=" + quote(t) + "&work_mode=remote",
    "filter_param": "work_mode=remote",
    "filter_clicks": ["label:has-text('Work from home')", "label:has-text('Remote')",
                      "button:has-text('Work from home')", "button:has-text('Remote')"],
    "link_sel": "a[href*='/job-']",
    "id_re": r"/job-(\d+)",
    "apply_sel": "button:has-text('Apply'), a:has-text('Apply')",
}


def run(ctx, cfg):
    run_portal(ctx, cfg, SPEC)
