"""Daily summary of what the bot did."""
from collections import Counter
from datetime import datetime

from common import read_rows


def print_report():
    today = datetime.now().date().isoformat()
    rows = [r for r in read_rows() if r["timestamp"].startswith(today)]
    print(f"\n===== Report for {today} =====")
    if not rows:
        print("Nothing processed today.")
        return
    for st, n in Counter(r["status"].split(":")[0] for r in rows).items():
        print(f"  {st:28s} {n}")
    print("\nApplied / ready jobs:")
    print(f"{'Portal':9} {'Company':28} {'Title':38} Status")
    for r in rows:
        if r["status"] in ("applied", "filled_awaiting_submit"):
            print(f"{r['portal']:9} {r['company'][:27]:28} {r['job_title'][:37]:38} {r['status']}")
    todo = [r for r in rows if r["status"].startswith("needs_manual")]
    if todo:
        print("\nNeed your manual help:")
        for r in todo:
            print(f"  - {r['job_title']} @ {r['company']}: {r['job_url']}")
    print("\nTip: check your email and phone - recruiters call from the numbers on your profile.")
