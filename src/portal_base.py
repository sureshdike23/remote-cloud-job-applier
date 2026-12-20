"""Shared single-tab engine for Instahyre / Cutshort / Hirist / Wellfound.
Each portal file only supplies selectors; selectors are best-effort and may need tuning."""
import re

from browser_manager import get_tab
from common import (already_processed, applied_today, badge_text, human_delay, record,
                    remote_verdict, scoped_text, settings, title_matches, ROOT)
from form_filler import FormFiller

GENERIC_HEADER = ["header", "[class*='job-header']", "[class*='jobHeader']", "[class*='JobHeader']",
                  "[class*='job-title']", "[class*='location']"]
GENERIC_DESC = ["[class*='description']", "[class*='Description']", "[class*='job-detail']",
                "article", "main"]


def apply_remote_filter(page, spec):
    """Make sure the portal's own Remote / Work-From-Home filter is on BEFORE scraping cards.
    URL parameter (spec['filter_param'], checked to survive the page load) and/or UI clicks
    (spec['filter_clicks']). Returns True when the filter is confirmed active."""
    active = bool(spec.get("filter_param")) and spec["filter_param"] in page.url
    for sel in spec.get("filter_clicks", []):
        try:
            el = page.locator(sel).first
            if el.count() and el.is_visible():
                el.click(timeout=3000)
                page.wait_for_timeout(2500)
                active = True
                break
        except Exception:
            continue
    return active


def run_portal(ctx, cfg, spec):
    """spec keys: name, search_url(title), link_sel, id_re, apply_sel, submit_sel (optional)."""
    name = spec["name"]
    s = settings()
    filler = FormFiller(cfg)
    page = get_tab(ctx, name)
    for title in cfg["target_titles"]:
        if applied_today() >= s["max_daily"]:
            print(f"Daily cap reached. Stopping {name}.")
            return
        print(f"[{name}] Searching: {title}")
        try:
            page.goto(spec["search_url"](title), timeout=45000)
            page.wait_for_timeout(4000)
            filter_on = apply_remote_filter(page, spec)  # before collecting cards
            if not filter_on:
                print(f"   ! {name}: Remote/WFH filter not confirmed - jobs need 'remote' wording to pass.")
            jobs = _collect(page, spec)
        except Exception as e:
            print(f"   could not load search ({str(e)[:60]}). Are you logged in?")
            continue
        for job_id, href in jobs.items():
            if applied_today() >= s["max_daily"]:
                return
            if already_processed(name, job_id, href):
                continue
            try:
                ok = _apply_one(page, spec, job_id, href, cfg, s, filler, filter_on)
                print(f"   {'OK ' if ok else 'skip'} {job_id}")
            except Exception as e:
                record(name, job_id, "unknown", "unknown", href, f"error:{str(e)[:100]}")
            human_delay(s)


def _collect(page, spec):
    out = {}
    for a in page.locator(spec["link_sel"]).all():
        href = a.get_attribute("href") or ""
        if href.startswith("/"):
            href = spec["base"] + href
        m = re.search(spec["id_re"], href)
        if m and href not in out.values():
            out[m.group(1)] = href.split("?")[0]
    return out


def _first_text(page, sels, default):
    for sel in sels:
        try:
            loc = page.locator(sel)
            if loc.count():
                t = loc.first.inner_text().strip()
                if t:
                    return t.split("\n")[0]
        except Exception:
            pass
    return default


def _apply_one(page, spec, job_id, href, cfg, s, filler, filter_on=False):
    name = spec["name"]
    page.goto(href, timeout=45000)
    page.wait_for_timeout(3500)
    title = _first_text(page, ["h1"], "unknown")
    company = _first_text(page, spec.get("company_sel", ["[class*='company']"]), "unknown")
    if not title_matches(title, cfg):
        record(name, job_id, title, company, href, "skipped_title:no target title / domain+role match")
        return False
    scope = "\n".join([title, badge_text(page),
                       scoped_text(page, spec.get("header_sel", GENERIC_HEADER) + spec.get("desc_sel", GENERIC_DESC))])
    ok, why = remote_verdict(scope, cfg, filter_active=filter_on)
    if not ok:
        record(name, job_id, title, company, href, f"skipped_not_remote:{why}")
        return False
    btn = page.locator(spec["apply_sel"]).first
    if not btn.count():
        record(name, job_id, title, company, href, "skipped_no_apply_button:already applied or external")
        return False
    btn.click()
    page.wait_for_timeout(2500)
    dialog = page.locator("div[role='dialog'], [class*='modal']").first
    form = dialog if dialog.count() else page.locator("body")
    unknown = filler.fill_all(form)
    for up in form.locator("input[type='file']").all():
        try:
            up.set_input_files(str(ROOT / cfg["candidate"]["resume"]))
        except Exception:
            pass
    if unknown:
        if s["auto_submit"]:
            record(name, job_id, title, company, href, "skipped_unknown_question:" + "|".join(unknown)[:150])
            _close(page)
        else:
            record(name, job_id, title, company, href, "needs_manual:" + "|".join(unknown)[:150])
            input(f"   Unknown question {unknown}. Finish by hand, then press ENTER... ")
        return False
    submit = form.locator(spec.get("submit_sel", "button:has-text('Submit'), button:has-text('Send'), "
                                   "button:has-text('Apply'), button:has-text('Continue')"))
    if s["auto_submit"]:
        if submit.count():
            submit.first.click()
            page.wait_for_timeout(2000)
        record(name, job_id, title, company, href, "applied")
        return True
    print(f"   >> Ready: {title} @ {company}")
    input("   Check the form, submit it in the browser, then press ENTER here... ")
    record(name, job_id, title, company, href, "filled_awaiting_submit")
    return True


def _close(page):
    try:
        page.keyboard.press("Escape")
    except Exception:
        pass
