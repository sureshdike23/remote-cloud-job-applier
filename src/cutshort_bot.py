"""cutshort: single-tab bot (selectors are best-effort; adjust if the site changes)."""
from urllib.parse import quote

from portal_base import run_portal

SPEC = {
    "name": "cutshort",
    "base": "https://cutshort.io",
    "search_url": lambda t: "https://cutshort.io/jobs?q=" + quote(t) + "&workMode=remote",
    "filter_param": "workMode=remote",
    "filter_clicks": ["label:has-text('Remote')", "button:has-text('Remote')",
                      "label:has-text('Work from home')"],
    "link_sel": "a[href*='/job/']",
    "id_re": r"/job/([\w-]+)",
    "apply_sel": "button:has-text('Apply'), button:has-text('Interested')",
}


def run(ctx, cfg):
    run_portal(ctx, cfg, SPEC)
