"""Launches Chromium with a persistent profile so logins are remembered."""
from contextlib import contextmanager

from playwright.sync_api import sync_playwright

from common import ROOT

PROFILE_DIR = ROOT / "browser_profile"


@contextmanager
def launch(headless=False):
    PROFILE_DIR.mkdir(exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE_DIR),
            headless=headless,
            viewport={"width": 1366, "height": 850},
            args=["--disable-blink-features=AutomationControlled", "--hide-crash-restore-bubble"],
        )
        try:
            yield ctx
        finally:
            ctx.close()


PORTAL_ORDER = ["linkedin", "naukri", "instahyre", "cutshort", "hirist", "wellfound"]
LOGIN_URLS = {
    "linkedin": "https://www.linkedin.com/login",
    "naukri": "https://www.naukri.com/nlogin/login",
    "instahyre": "https://www.instahyre.com/login/",
    "cutshort": "https://cutshort.io/login",
    "hirist": "https://www.hirist.tech/login",
    "wellfound": "https://wellfound.com/login",
}
_TABS = {}


def get_tab(ctx, name):
    """ONE tab per portal. Reuses existing/blank tabs before ever opening a new one."""
    page = _TABS.get(name)
    if page is not None and not page.is_closed():
        return page
    used = {id(p) for p in _TABS.values()}
    free = [p for p in ctx.pages if id(p) not in used and not p.is_closed()]
    page = free[0] if free else ctx.new_page()
    _TABS[name] = page
    return page


def login_only():
    """Open one tab per portal so the user can log in by hand once."""
    with launch() as ctx:
        for name in PORTAL_ORDER:
            tab = get_tab(ctx, name)
            try:
                tab.goto(LOGIN_URLS[name], timeout=45000)
            except Exception as e:
                print(f"  (could not open {name}: {e})")
        print("\nLog in on each tab: " + ", ".join(PORTAL_ORDER) + ". Handle OTP/2FA yourself.")
        input("When ALL are logged in, come back here and press ENTER to save and close... ")
    print("Saved! You will not need to log in again for a while.")
