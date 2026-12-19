# 🤖 Remote Cloud Job Applier

## What does this robot do?

Think of it as a **helper that looks for jobs while you sleep**. Every time you start it, it:

1. 🔎 **Searches 6 job websites** for cloud jobs: **LinkedIn, Naukri, Instahyre, Cutshort, Hirist, Wellfound**.
2. 🌍 **Checks "global remote" career pages** (Remotive, Remote OK, We Work Remotely and some company career pages) and saves direct links for you.
3. 🏠 **Keeps only 100% Remote / Work-From-Home jobs.** Hybrid, On-site, Work-from-Office and Relocation jobs are thrown away.
4. ✍️ **Fills in the application** (your name, phone, experience, resume) and **applies**.
5. 📒 **Writes every job it touched** into a notebook (`data/applied_jobs.csv`) so it never repeats a job.
6. 📧 **Emails you a Gmail report** with 3 tables (what it applied to, direct career links, and what it skipped and why).

It is **safe by default**: it waits for YOU to press Submit unless you switch on full auto mode.

> ⚠️ Job websites may not allow robots. Use this at your own risk, keep the daily limit low, and never share your login folder.

---

## Before you start (what you need)

- A computer (Mac, Windows or Linux)
- **Python 3.9 or newer** → check by typing `python3 --version` in a terminal
- **Git** → check by typing `git --version`
- Accounts on the job sites (LinkedIn, Naukri, …)
- Your **resume as a PDF**
- (Optional) A Gmail account for the email report

> 💡 *Terminal* = the black text window. On Mac: press `Cmd + Space`, type **Terminal**. On Windows: search **PowerShell**.

---

## ✅ Step 1 – Download the project and install it

Copy and paste these lines one by one (press Enter after each):

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/remote-cloud-job-applier.git
cd remote-cloud-job-applier
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

- Windows? Use `.venv\Scripts\activate` instead of `source .venv/bin/activate`.
- `YOUR-GITHUB-USERNAME` = the GitHub account where this project lives.
- When it works, your terminal line starts with `(.venv)`.

---

## ✅ Step 2 – Put YOUR details in (very important!)

The project comes with **example** files full of fake details. You must make your own copies and replace the fake details.

```bash
cp config.example.yaml config.yaml
cp env.example .env
```
(Windows: use `copy` instead of `cp`.)

Your copies `config.yaml` and `.env` are **private** – they are never uploaded to GitHub.

### 2a. Open `config.yaml` and change these fields

| Find this | Change it to |
|---|---|
| `name: "Your Full Name"` | your real name |
| `email: "your.email@example.com"` | your real email |
| `phone: "9999999999"` | your real phone number |
| `phone_secondary: "8888888888"` | another phone number (or the same one) |
| `github: "https://github.com/your-username"` | your GitHub link |
| `resume: "resume/Your_Resume.pdf"` | the name of your resume file (see 2c) |
| `years_experience: "10"` | your total years of experience |
| `current_ctc: "20"` | your current salary (number only, in lakhs) |
| `expected_ctc: "30"` | the salary you want (number only) |
| `notice_period: "60"` and `notice_period_text: "60 days"` | your notice period in days |
| `keyword_answers:` list | years of experience for each skill (aws, azure, terraform …) |

Also change the job titles in `target_titles` if you want different jobs.

### 2b. Open `.env` and change these

| Setting | What it means |
|---|---|
| `AUTO_SUBMIT=false` | **false** = robot fills the form and waits for you to press Submit (safe, start here). **true** = robot submits by itself and skips any question it doesn't know. |
| `MAX_DAILY_APPLICATIONS=25` | Stops after this many per day (keeps your accounts safe). |
| `MIN_DELAY` / `MAX_DELAY` | Random waiting time in seconds, like a human. |
| `SMTP_USER=your_gmail_address@gmail.com` | the Gmail that **sends** the report |
| `SMTP_APP_PASSWORD=your_16_letter_app_password` | a special Gmail **App Password** (see below) |
| `NOTIFY_EMAIL=where_to_send_summary@gmail.com` | where the report is **delivered** |

**How to get a Gmail App Password (2 minutes):**
1. Go to your Google Account → **Security** → turn on **2-Step Verification**.
2. Open <https://myaccount.google.com/apppasswords>.
3. Make a new app password. Copy the 16 letters into `SMTP_APP_PASSWORD`.

(No Gmail? Leave those three empty – the robot just skips the email.)

### 2c. Add your resume
Put your PDF in the `resume/` folder and make sure the file name matches the `resume:` line in `config.yaml`.

---

## ✅ Step 3 – Log in once (one time only)

```bash
python src/main.py --login-only
```

A browser opens with **6 tabs**. In each tab, log in yourself (type any OTP/2-step code). When **all 6** are logged in, go back to the terminal and press **Enter**. The browser remembers you in a private folder called `browser_profile/`.

---

## ✅ Step 4 – Run it

**Run by hand:**
```bash
source .venv/bin/activate
python src/main.py --portal all
```

Or pick one place only:
```bash
python src/main.py --portal linkedin
# naukri | instahyre | cutshort | hirist | wellfound | global
```

- With `AUTO_SUBMIT=false` the robot says **"Check the form… press ENTER"**. Look at the form, click **Submit** in the browser, then press Enter in the terminal.
- The robot uses **one tab per website** and never fills your screen with tabs.

**Run it automatically every day (optional):**

*Mac / Linux* – type `crontab -e` and add this line (runs at 9:00 AM; change the folder path to yours). Set `AUTO_SUBMIT=true` first, because nobody will be there to press Enter:
```
0 9 * * * cd /full/path/to/remote-cloud-job-applier && .venv/bin/python src/main.py --portal all >> data/run.log 2>&1
```
*Windows* – open **Task Scheduler** → *Create Basic Task* → run `.venv\Scripts\python.exe` with the argument `src\main.py --portal all`, start in the project folder.

---

## ✅ Step 5 – Read your results

### 📧 The Gmail report (arrives after every run, even with 0 jobs)
| Table | What it shows |
|---|---|
| **Table 1 – Successfully Applied Jobs** | Jobs the robot applied to (or filled and is waiting for you). |
| **Table 2 – Global USD & All-Remote Direct Career Links** | Remote jobs worldwide with the **official apply link**. Click and apply yourself. |
| **Table 3 – Skipped / Needs Attention Log** | Every job it did NOT apply to, with the **exact reason**, e.g. `skipped_not_remote`, `skipped_unknown_question`, `skipped_title`. |

### 📒 `data/applied_jobs.csv`
Open it with Excel or Google Sheets. Columns: `timestamp, portal, job_id, job_title, company, job_url, status`.

Quick summary in the terminal any time:
```bash
python src/main.py --report
```

---

## 🆘 Troubleshooting

| Problem | What to do |
|---|---|
| `command not found: python` | Use `python3` instead. |
| `No module named playwright` | Run `source .venv/bin/activate` first, then Step 1 install lines again. |
| `config.yaml not found` | Do Step 2: `cp config.example.yaml config.yaml`. |
| `Resume not found` | Put your PDF in `resume/` and match the name in `config.yaml`. |
| It asks me to log in again | Run `python src/main.py --login-only` again. |
| Many jobs say `skipped_unknown_question` | The job asked something the robot doesn't know. Add the answer in `config.yaml` (`screening` section). |
| A good job was skipped | Look at Table 3's reason. If it is wrong, the website probably changed – ask a grown-up developer to update the page selectors in `src/`. |
| LinkedIn shows a puzzle (CAPTCHA) | Solve it by hand, lower `MAX_DAILY_APPLICATIONS`, try again tomorrow. |
| No email arrived | Check `SMTP_USER`, `SMTP_APP_PASSWORD` (16 letters, from the App Passwords page) and your spam folder. |

## 🛡️ Safety rules (please read!)

1. **Never share** `.env`, `config.yaml` or the `browser_profile/` folder – they hold your passwords and details. They are already blocked from GitHub by `.gitignore`.
2. **Start with `AUTO_SUBMIT=false`** and check a few applications before trusting the robot.
3. **Keep the daily limit small** (25 or less) so the websites don't block you.
4. Only fill in the truth. The answers in `config.yaml` are sent to real recruiters.
5. Websites change often. If something stops working, check Table 3 in the email first.

## 🗂️ What's inside

```
src/main.py                the start button
src/browser_manager.py     opens the browser, one tab per site
src/*_bot.py               one robot per website
src/global_remote_scanner.py  finds global remote career links
src/form_filler.py         answers questions using config.yaml
src/email_notifier.py      sends the 3-table Gmail report
config.example.yaml        copy to config.yaml and edit
env.example                copy to .env and edit
```
