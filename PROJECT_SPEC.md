# PROJECT SPECIFICATION: Automated Remote Cloud & DevOps Job Finder and Applier

## 1. Objective & Scope
Build an end-to-end Python + Playwright browser automation system orchestrated by Claude Code for a **Cloud & DevOps professional** (AWS, Azure, Terraform, CI/CD, Kubernetes, Linux). The tool searches **LinkedIn** and **Naukri.com**, filters strictly for **100% Remote (Work From Home)** jobs matching the exact target roles below, fills out application forms, and tracks all applications to maximize direct recruiter calls and interview emails.

## 2. Candidate Profile & Contact Information
- **Candidate Name:** Your Full Name
- **Experience:** 15+ Years in Cloud & DevOps (AWS, Azure, Terraform, CI/CD, Kubernetes, RedHat Linux)
- **Email ID:** your.email@example.com
- **Primary Contact Number:** 9999999999
- **Secondary Contact Number:** 8888888888
- **Work Preference:** Remote / Work From Home ONLY (Strictly zero On-site or Hybrid roles)
- **GitHub Profile:** https://github.com/your-username
- **LinkedIn Profile:** https://linkedin.com
- **Naukri Profile:** (your own Naukri profile URL)
- **Resume File:** `./resume/Your_Resume.pdf`

## 3. Target Job Titles (Strict Inclusion List)
Only search and apply to jobs whose titles match or directly map to:
1. `Cloud Operation Manager` (including `Cloud Operations Manager`)
2. `Cloud Engineer`
3. `Cloud AI Engineer`
4. `Cloud, DevOps Engineer` / `Cloud DevOps Engineer`
5. `Cloud Lead`
6. `Cloud Architect`
7. `Cloud Consultant`
8. `Cloud Operation Leads` / `Cloud Operations Lead`

## 4. Mandatory Filtering, Safety & Deduplication Rules
1. **Remote-Only Enforcement:** Must explicitly have `Remote` or `Work from home` status. Reject any listing containing `Hybrid`, `On-site`, `Work from Office`, or mandatory relocation in the title, location tag, or description body.
2. **Duplicate Prevention:** Store every processed job in `./data/applied_jobs.csv` (`timestamp, portal, job_id, job_title, company, job_url, status`). Skip any job ID or URL already present.
3. **Human-Safe Rate Limiting:** Use randomized delays (5–15 seconds between clicks/applications) and a configurable daily cap (`MAX_DAILY_APPLICATIONS=25`) so LinkedIn and Naukri accounts remain safe from bot restrictions.
4. **Submission Mode Toggle (`AUTO_SUBMIT` in `.env`):**
   - `AUTO_SUBMIT=false` (Default safe mode): Fills every field and uploads resume, then pauses at the final Submit button for 1-click user confirmation.
   - `AUTO_SUBMIT=true`: Submits automatically when all screening fields match known answers in `config.yaml`.

## 5. Folder Structure & Architecture
```text
remote-cloud-job-applier/
├── CLAUDE.md                 # Concise project instructions for Claude Code
├── PROJECT_SPEC.md           # Full A-to-Z specification
├── README.md                 # Beginner/kid-friendly A-to-Z setup & deployment guide
├── requirements.txt          # Python dependencies (playwright, python-dotenv, pyyaml, pandas)
├── config.yaml               # Target titles, experience (15 yrs), CTC, notice period, screening answers
├── .env.example              # Template for runtime flags (AUTO_SUBMIT, MAX_DAILY_APPLICATIONS)
├── .gitignore                # Strictly ignores .env, browser_profile/, data/*.csv, __pycache__/
├── resume/
│   └── Your_Resume.pdf
├── data/
│   └── applied_jobs.csv
└── src/
    ├── main.py               # Master CLI runner (--portal linkedin|naukri|all, --login-only)
    ├── browser_manager.py    # Launches persistent Chromium profile (./browser_profile)
    ├── linkedin_bot.py       # Filters Remote + Easy Apply jobs, parses JD, fills Easy Apply modal
    ├── naukri_bot.py         # Refreshes profile timestamp, filters WFH jobs, answers Naukri chatbot
    ├── form_filler.py        # Maps screening questions (years of exp, phone, email, CTC) from config.yaml
    └── report.py             # Generates daily summary table of applied jobs & recruiter contacts
```

## 6. Portal Execution Flows
### A. First-Time Login Mode (`python src/main.py --login-only`)
- Opens Chrome with `./browser_profile` so the user can log into LinkedIn (`linkedin.com`) and Naukri (`naukri.com`) manually once (handling 2FA/OTP safely). Session cookies persist locally.

### B. LinkedIn Automation (`src/linkedin_bot.py`)
- Searches each of the 8 target titles with `f_WT=2` (Remote) and `f_AL=true` (Easy Apply).
- Scans job description text to confirm no hidden "hybrid/onsite" requirement exists.
- Auto-fills contact info (email and phone from `config.yaml`), uploads `./resume/Your_Resume.pdf`, answers experience questions (`15` years), and submits/pauses per `AUTO_SUBMIT`.

### C. Naukri.com Automation (`src/naukri_bot.py`)
- Opens Naukri profile (its profile page) and performs a minor profile/resume save to bump profile freshness in recruiter searches.
- Searches each of the 8 target titles with `Work Mode = Work from home`.
- Clicks `Apply` and answers Naukri's side-drawer chatbot questions using `config.yaml`.

## 7. Documentation & GitHub Push Requirements
1. **README.md:** Write an ultra-clear, A-to-Z guide in plain, simple language so even a kid or total beginner can install, configure, log in, run, and troubleshoot the project step by step.
2. **Security Audit:** Verify `.env`, `browser_profile/`, and `data/*.csv` are listed in `.gitignore` and never committed.
3. **GitHub Deployment:** Initialize Git, create a new public repository named `remote-cloud-job-applier` under the user's own GitHub account, and push the entire codebase.

