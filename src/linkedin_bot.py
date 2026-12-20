"""LinkedIn: Remote + Easy Apply search and application."""
import re
from urllib.parse import quote

from browser_manager import get_tab
from common import (already_processed, applied_today, human_delay, remote_verdict,
                    record, scoped_text, settings, title_matches, ROOT)
from form_filler import FormFiller

PORTAL = "linkedin"
# Right-hand job details pane (two-pane search layout) or the full job page
PANE_SEL = ".jobs-search__job-details--container, .jobs-details__main-content, .jobs-details"
HEADER_SEL = [".job-details-jobs-unified-top-card__container--two-pane",
              ".jobs-unified-top-card", ".top-card-layout",
              ".job-details-jobs-unified-top-card__primary-description-container",
              ".job-details-fit-level-preferences",  # workplace-type pills (Remote / Hybrid / On-site)
              ".jobs-unified-top-card__workplace-type"]
DESC_SEL = ["#job-details", ".jobs-description__content", ".jobs-description", ".description__text"]


def search_url(title):
    return ("https://www.linkedin.com/jobs/search/?keywords=" + quote(title)
            + "&f_WT=2&f_AL=true&f_TPR=r259200&sortBy=DD")


def collect_jobs(page):
    page.wait_for_timeout(3000)
    jobs = {}
    for a in page.locator("a[href*='/jobs/view/']").all():
        href = a.get_attribute("href") or ""
        m = re.search(r"/jobs/view/(\d{8,12})", href)
        if m and m.group(1) not in jobs:
            jobs[m.group(1)] = (a.inner_text().split("\n")[0].strip() or "unknown")
    return jobs


def open_job_pane(page, job_id, keywords):
    """Click the job's card in the results list (falls back to the currentJobId URL), then wait for
    the right-hand details pane to hold real text. Returns True when the pane is populated."""
    clicked = False
    try:
        card = page.locator(f"[data-job-id='{job_id}'], li[data-occludable-job-id='{job_id}'], "
                            f"a[href*='/jobs/view/{job_id}']").first
        if card.count():
            card.scroll_into_view_if_needed(timeout=3000)
            card.click(timeout=5000)
            clicked = True
    except Exception:
        pass
    for attempt in range(2):
        if not clicked or attempt:
            page.goto(f"https://www.linkedin.com/jobs/search/?currentJobId={job_id}&keywords={quote(keywords)}"
                      "&f_WT=2&f_AL=true", timeout=45000)
        try:
            page.wait_for_selector(PANE_SEL, timeout=8000)
            # wait until the pane is not an empty skeleton
            page.wait_for_function(
                """sel => { const e = document.querySelector(sel);
                            return e && e.innerText.trim().length > 80; }""",
                arg=PANE_SEL, timeout=8000)
            return True
        except Exception:
            clicked = False  # retry once via direct URL
    return False


def apply_one(page, job_id, list_title, cfg, s, filler, keywords="", remote_filter=True):
    url = f"https://www.linkedin.com/jobs/view/{job_id}/"
    pane_ok = open_job_pane(page, job_id, keywords)
    if not pane_ok:  # last resort: the full job page
        page.goto(url, timeout=45000)
        page.wait_for_timeout(4000)
    try:
        title = page.locator(".job-details-jobs-unified-top-card__job-title, "
                             ".jobs-unified-top-card__job-title, h1").first.inner_text(timeout=3000).strip()
    except Exception:
        title = list_title
    try:
        company = page.locator(".job-details-jobs-unified-top-card__company-name, "
                               ".jobs-unified-top-card__company-name, .topcard__org-name-link"
                               ).first.inner_text(timeout=3000).strip()
    except Exception:
        company = "unknown"

    if not title_matches(title, cfg):
        record(PORTAL, job_id, title, company, url, "skipped_title:no target title / domain+role match")
        return False
    # Header (workplace tag) + description of the details pane - NOT sidebar/footer filter menus.
    # The search URL uses f_WT=2 (Remote), so the job is Remote unless hybrid/on-site wording appears.
    scope = scoped_text(page, HEADER_SEL + DESC_SEL)
    if not scope.strip():
        scope = scoped_text(page, [PANE_SEL])
    ok, why = remote_verdict(scope, cfg, filter_active=remote_filter)
    if not ok:
        record(PORTAL, job_id, title, company, url, f"skipped_not_remote:{why}")
        return False

    btn = page.locator("button.jobs-apply-button:has-text('Easy Apply'), button:has-text('Easy Apply')").first
    if not btn.count():
        record(PORTAL, job_id, title, company, url, "skipped_no_easy_apply:no Easy Apply button")
        return False
    btn.click()
    page.wait_for_timeout(2000)
    modal = page.locator("div[role='dialog']").first

    # Walk through steps (max 10)
    for _ in range(10):
        unknown = filler.fill_all(modal)
        up = modal.locator("input[type='file']")
        if up.count():
            try:
                up.first.set_input_files(str(ROOT / cfg["candidate"]["resume"]))
            except Exception:
                pass
        if unknown:
            if s["auto_submit"]:
                record(PORTAL, job_id, title, company, url, "skipped_unknown_question:" + "|".join(unknown)[:150])
                print(f"   ! Unknown question(s) {unknown}. Skipping job.")
            else:
                record(PORTAL, job_id, title, company, url, "needs_manual:" + "|".join(unknown)[:150])
                print(f"   ! Unknown question(s) {unknown}. Please finish this one by hand in the browser.")
                input("   Press ENTER here when done (or to skip)... ")
            _dismiss(page)
            return False
        human_delay(s)
        submit = modal.locator("button:has-text('Submit application')")
        nxt = modal.locator("button:has-text('Next'), button:has-text('Review')")
        if submit.count():
            if s["auto_submit"]:
                submit.first.click()
                page.wait_for_timeout(2000)
                record(PORTAL, job_id, title, company, url, "applied")
                _dismiss(page)
                return True
            print(f"   >> Ready: {title} @ {company}")
            input("   Check the form, click Submit in the browser, then press ENTER here... ")
            record(PORTAL, job_id, title, company, url, "filled_awaiting_submit")
            _dismiss(page)
            return True
        if nxt.count():
            nxt.first.click()
            page.wait_for_timeout(1500)
        else:
            break
    record(PORTAL, job_id, title, company, url, "failed_form:Easy Apply steps did not reach Submit")
    _dismiss(page)
    return False


def _dismiss(page):
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(800)
        d = page.locator("button:has-text('Discard')")
        if d.count():
            d.first.click()
    except Exception:
        pass


def run(ctx, cfg):
    s = settings()
    filler = FormFiller(cfg)
    page = get_tab(ctx, PORTAL)  # this portal's single tab
    for title in cfg["target_titles"]:
        if applied_today() >= s["max_daily"]:
            print("Daily cap reached. Stopping LinkedIn.")
            break
        print(f"[LinkedIn] Searching: {title}")
        page.goto(search_url(title))
        remote_filter = "f_WT=2" in search_url(title)
        for job_id, lt in collect_jobs(page).items():
            if applied_today() >= s["max_daily"]:
                break
            if already_processed(PORTAL, job_id, f"https://www.linkedin.com/jobs/view/{job_id}/"):
                continue
            try:
                ok = apply_one(page, job_id, lt, cfg, s, filler, title, remote_filter)
                print(f"   {'OK ' if ok else 'skip'} {job_id} {lt}")
            except Exception as e:
                record(PORTAL, job_id, lt, "unknown", "", f"error:{str(e)[:80]}")
            human_delay(s)
