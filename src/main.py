"""Master CLI:
  python src/main.py --login-only
  python src/main.py --portal linkedin|naukri|instahyre|cutshort|hirist|wellfound|global|all
  python src/main.py --report
"""
import argparse
import importlib
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))

from common import ROOT, load_config, settings  # noqa: E402

BROWSER_PORTALS = ["instahyre", "cutshort", "hirist", "wellfound", "naukri", "linkedin"]
CHOICES = BROWSER_PORTALS + ["global", "all"]


def main():
    ap = argparse.ArgumentParser(description="Remote Cloud Job Applier")
    ap.add_argument("--portal", choices=CHOICES, default="all")
    ap.add_argument("--login-only", action="store_true", help="open one tab per portal to log in once")
    ap.add_argument("--report", action="store_true", help="show today's summary and exit")
    a = ap.parse_args()

    import report
    if a.report:
        report.print_report()
        return

    import browser_manager
    if a.login_only:
        browser_manager.login_only()
        return

    cfg = load_config()
    s = settings()
    print(f"AUTO_SUBMIT={s['auto_submit']}  daily cap={s['max_daily']}")
    wanted = BROWSER_PORTALS if a.portal == "all" else ([a.portal] if a.portal != "global" else [])
    run_global = a.portal in ("global", "all")
    errors = []

    if wanted:
        if not (ROOT / cfg["candidate"]["resume"]).exists():
            sys.exit(f"Resume not found: put your PDF at {cfg['candidate']['resume']}")
        with browser_manager.launch() as ctx:
            for name in wanted:
                try:
                    importlib.import_module(f"{name}_bot").run(ctx, cfg)
                except Exception as e:  # one broken portal must not stop the others
                    errors.append(f"{name}: {str(e)[:100]}")
                    print(f"[{name}] stopped with error: {e}")
    if run_global:
        try:
            importlib.import_module("global_remote_scanner").run(cfg)
        except Exception as e:
            errors.append(f"global: {str(e)[:100]}")
            print(f"[global] stopped with error: {e}")

    report.print_report()
    import email_notifier
    info = f"Portals run: {', '.join(wanted + (['global'] if run_global else []))}. " \
           f"AUTO_SUBMIT={s['auto_submit']}." + (f" Errors: {'; '.join(errors)}" if errors else "")
    email_notifier.send_daily_email(info)  # always sent, even with 0 jobs


if __name__ == "__main__":
    main()
