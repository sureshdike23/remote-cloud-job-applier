"""Naukri: profile refresh, WFH search, Apply + chatbot answers."""
import re
from urllib.parse import quote

from browser_manager import get_tab
from common import (already_processed, applied_today, human_delay, remote_verdict,
                    record, scoped_text, settings, title_matches, ROOT)
from form_filler import FormFiller

PORTAL = "naukri"
HEADER_SEL = ["[class*='jhc__wrapper']", "[class*='jd-header']", "header[class*='job']"]
DESC_SEL = ["[class*='dang-inner-html']", "[class*='job-desc']", "section[class*='JDC']"]
PROFILE_URL = "https://www.naukri.com/mnjuser/profile"


def refresh_profile(page, cfg):
    """Re-upload resume so the profile timestamp updates (recruiters see fresh profiles)."""
    page.goto(PROFILE_URL)
    page.wait_for_timeout(4000)
    resume = ROOT / cfg["candidate"]["resume"]
    try:
        inp = page.locator("input[type='file']").first
        if resume.exists() and inp.count():
            inp.set_input_files(str(resume))
            page.wait_for_timeout(3000)
            print("[Naukri] Profile refreshed (resume re-saved).")
            return
    except Exception:
        pass
    # fallback: open headline edit and save without changes
    try:
        page.locator("span.edit.icon, .resumeHeadline .edit").first.click()
        page.wait_for_timeout(1500)
        page.locator("button:has-text('Save')").first.click()
        print("[Naukri] Profile refreshed (headline saved).")
    except Exception:
        print("[Naukri] Could not refresh profile automatically - skipping.")


def search_url(title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return f"https://www.naukri.com/{slug}-jobs?wfhType=2&jobAge=3&sort=date&k={quote(title)}"


def collect(page):
    page.wait_for_timeout(4000)
    out = {}
    for a in page.locator("a.title").all():
        href = a.get_attribute("href") or ""
        m = re.search(r"-(\d{8,})", href)
        if m:
            out[m.group(1)] = (a.inner_text().strip(), href)
    return out


def chatbot(page, filler, s):
    """Answer Naukri's side drawer chatbot. Returns list of unknown questions."""
    unknown = []
    for _ in range(8):
        page.wait_for_timeout(1500)
        drawer = page.locator(".chatbot_DrawerContentWrapper, .chatbot_Drawer").first
        if not drawer.count():
            break
        msgs = drawer.locator(".botMsg, .botItem")
        q = msgs.last.inner_text() if msgs.count() else ""
        ans = filler.answer_for(q)
        box = drawer.locator("div.textArea[contenteditable='true'], input[type='text']").first
        if box.count():
            if ans is None:
                unknown.append(q[:80])
                break
            box.fill(str(ans)) if box.evaluate("e => e.tagName") == "INPUT" else box.type(str(ans))
        else:
            opt = drawer.locator(f".ssrc__label:text-is('{ans}'), label:text-is('{ans}')")
            if ans and opt.count():
                opt.first.click()
        save = drawer.locator(".sendMsg, button:has-text('Save'), button:has-text('Send')")
        if save.count():
            save.first.click()
    return unknown


def apply_one(page, job_id, title, href, cfg, s, filler):
    if True:  # single shared tab: never opened or closed here
        page.goto(href)
        page.wait_for_timeout(3500)
        scope = scoped_text(page, HEADER_SEL + DESC_SEL)  # not the whole page body
        try:
            company = page.locator("a.jd-header-comp-name, .jd-header-comp-name").first.inner_text().strip()
        except Exception:
            company = "unknown"
        if not title_matches(title, cfg):
            record(PORTAL, job_id, title, company, href, "skipped_title:title has no cloud + role keyword")
            return False
        ok, why = remote_verdict(scope, cfg)
        if not ok:
            record(PORTAL, job_id, title, company, href, f"skipped_not_remote:{why}")
            return False
        btn = page.locator("button#apply-button, button:has-text('Apply')").first
        if not btn.count() or "company site" in btn.inner_text().lower():
            record(PORTAL, job_id, title, company, href, "skipped_external_apply:apply happens on company site")
            return False
        btn.click()
        unknown = chatbot(page, filler, s)
        if unknown:
            if s["auto_submit"]:
                record(PORTAL, job_id, title, company, href, "skipped_unknown_question:" + "|".join(unknown)[:150])
                print(f"   ! Unknown question {unknown}. Skipping job.")
            else:
                record(PORTAL, job_id, title, company, href, "needs_manual:" + "|".join(unknown)[:150])
                print(f"   ! Unknown question {unknown}. Finish by hand in the browser.")
                input("   Press ENTER when done (or to skip)... ")
            return False
        if s["auto_submit"]:
            record(PORTAL, job_id, title, company, href, "applied")
            return True
        print(f"   >> Ready: {title} @ {company}")
        input("   Confirm in the browser, then press ENTER here... ")
        record(PORTAL, job_id, title, company, href, "filled_awaiting_submit")
        return True


def run(ctx, cfg):
    s = settings()
    filler = FormFiller(cfg)
    page = get_tab(ctx, PORTAL)  # this portal's single tab
    refresh_profile(page, cfg)
    for title in cfg["target_titles"]:
        if applied_today() >= s["max_daily"]:
            print("Daily cap reached. Stopping Naukri.")
            break
        print(f"[Naukri] Searching: {title}")
        page.goto(search_url(title))
        for job_id, (t, href) in collect(page).items():
            if applied_today() >= s["max_daily"]:
                break
            if already_processed(PORTAL, job_id, href):
                continue
            try:
                ok = apply_one(page, job_id, t, href, cfg, s, filler)
                print(f"   {'OK ' if ok else 'skip'} {job_id} {t}")
            except Exception as e:
                record(PORTAL, job_id, t, "unknown", href, f"error:{str(e)[:80]}")
            human_delay(s)
