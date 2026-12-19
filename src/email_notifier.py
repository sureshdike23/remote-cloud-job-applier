"""Daily Gmail summary (SMTP SSL 465): 3 HTML tables + plain-text copy. Always sent, even for 0 jobs."""
import os
import smtplib
from collections import Counter
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

from common import read_rows, settings

APPLIED = ("applied", "filled_awaiting_submit")
FOUND = "direct_career_link_found"

TH = "style='border:1px solid #ccc;padding:6px;background:#f0f4f8;text-align:left'"
TD = "style='border:1px solid #ccc;padding:6px;vertical-align:top'"


def _split(rows):
    t1 = [r for r in rows if r["status"] in APPLIED]
    t2 = [r for r in rows if r["status"] == FOUND]
    t3 = [r for r in rows if r["status"] not in APPLIED and r["status"] != FOUND]
    return t1, t2, t3


def _reason(status):
    code, _, detail = status.partition(":")
    return f"{code} - {detail}" if detail else code


def _link(url):
    if not url:
        return "-"
    return f"<a href='{escape(url, quote=True)}'>{escape(url[:60])}</a>"


def _table(title, headers, rows, cells):
    head = "".join(f"<th {TH}>{h}</th>" for h in headers)
    if rows:
        body = "".join("<tr>" + "".join(f"<td {TD}>{c}</td>" for c in cells(r)) + "</tr>" for r in rows)
    else:
        body = f"<tr><td {TD} colspan='{len(headers)}'>None today.</td></tr>"
    return (f"<h3>{escape(title)} ({len(rows)})</h3>"
            f"<table style='border-collapse:collapse;font-size:13px'><tr>{head}</tr>{body}</table>")


def build_messages(rows, run_info=""):
    today = datetime.now().date().isoformat()
    t1, t2, t3 = _split(rows)
    counts = Counter(r["status"].split(":")[0] for r in t3)
    e = lambda v: escape(v or "")

    html = (f"<html><body style='font-family:Arial,sans-serif'>"
            f"<h2>Job applier run complete &ndash; {today}</h2>"
            f"<p>{escape(run_info)}<br><b>Applied:</b> {len(t1)} &nbsp; "
            f"<b>Direct career links:</b> {len(t2)} &nbsp; <b>Skipped / needs attention:</b> {len(t3)}</p>"
            + _table("Table 1 - Successfully Applied Jobs",
                     ["Timestamp", "Portal", "Company", "Job Title", "Direct Job Link", "Status"], t1,
                     lambda r: [e(r["timestamp"]), e(r["portal"]), e(r["company"]), e(r["job_title"]),
                                _link(r["job_url"]), e(r["status"])])
            + _table("Table 2 - Global USD & All-Remote Direct Career Links",
                     ["Timestamp", "Source", "Company", "Job Title", "Official Apply Link", "Status"], t2,
                     lambda r: [e(r["timestamp"]), e(r["portal"]), e(r["company"]), e(r["job_title"]),
                                _link(r["job_url"]), e(r["status"])])
            + _table("Table 3 - Skipped / Needs Attention Log",
                     ["Timestamp", "Portal", "Company", "Job Title", "Direct Job Link", "Exact Reason"], t3,
                     lambda r: [e(r["timestamp"]), e(r["portal"]), e(r["company"]), e(r["job_title"]),
                                _link(r["job_url"]), e(_reason(r["status"]))])
            + "<h3>Skipped counts</h3><ul>"
            + ("".join(f"<li>{escape(k)}: {v}</li>" for k, v in counts.items()) or "<li>none</li>")
            + "</ul></body></html>")

    def lines(title, rows, fmt):
        return [f"== {title} ({len(rows)}) =="] + ([fmt(r) for r in rows] or ["None today."]) + [""]
    text = "\n".join(
        [f"Job applier run complete - {today}", run_info, ""]
        + lines("Table 1 - Successfully Applied Jobs", t1,
                lambda r: f"{r['timestamp']} | {r['portal']} | {r['company']} | {r['job_title']} | {r['job_url']} | {r['status']}")
        + lines("Table 2 - Global USD & All-Remote Direct Career Links", t2,
                lambda r: f"{r['timestamp']} | {r['portal']} | {r['company']} | {r['job_title']} | {r['job_url']} | {r['status']}")
        + lines("Table 3 - Skipped / Needs Attention Log", t3,
                lambda r: f"{r['timestamp']} | {r['portal']} | {r['company']} | {r['job_title']} | {r['job_url']} | {_reason(r['status'])}")
        + ["Skipped counts:"] + ([f"  {k}: {v}" for k, v in counts.items()] or ["  none"]))
    return text, html, len(t1), len(t2), len(t3)


def send_daily_email(run_info=""):
    user = os.getenv("SMTP_USER", "").strip()
    pwd = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()
    to = os.getenv("NOTIFY_EMAIL", "").strip() or user
    if not (user and pwd and to):
        print("[Email] SMTP_USER / SMTP_APP_PASSWORD / NOTIFY_EMAIL not set - skipping email.")
        return False
    today = datetime.now().date().isoformat()
    rows = [r for r in read_rows() if r["timestamp"].startswith(today)]
    s = settings()
    info = run_info or f"AUTO_SUBMIT={s['auto_submit']}, daily cap={s['max_daily']}"
    text, html, a, f, k = build_messages(rows, info)
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Job Applier {today}: {a} applied, {f} career links, {k} skipped"
    msg["From"], msg["To"] = user, to
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
            server.login(user, pwd)
            server.sendmail(user, [to], msg.as_string())
        print(f"[Email] Summary sent to {to}.")
        return True
    except Exception as e:  # never crash the run because of email
        print(f"[Email] Could not send email: {e}")
        return False
