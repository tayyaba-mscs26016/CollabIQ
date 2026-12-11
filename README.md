# CollabIQ

*Smart teamwork, fair grades.* An **AI-powered data science tool for final-year (FYP) team projects.**

## Live app (no installation needed)

### https://collabiq-tayyaba.centralindia.cloudapp.azure.com

Works in any browser, on a laptop or a phone. It runs 24/7 on a Microsoft Azure server with automatic HTTPS.

### For the teacher: quick start (2 minutes)
1. Open the link above.
2. Click **Register**, choose **Teacher / Supervisor**, and create your account.
3. Open the project's **teacher invite link** (the student's *Team* page → *Teacher / supervisor only* → *Copy link*), or click **Join a project** and enter its **teacher code**. This adds you to the project.
   To explore everything with ready-made sample data and demo accounts instead, run it on your own computer (see below).
4. You now see the **Supervisor dashboard**, **Contribution**, **Predictions**, **Grading**, **Originality**,
   **Work log**, the **Progress report** and the official **Viva Room**. The **اردو / Roman** button in the header switches the whole app to Roman Urdu.

> Demo accounts are switched off on the live server (as in a real deployment).
> If the live link is ever offline (the Azure student subscription is time-limited), run the app on your own computer
> with the demo data: see [Run it on your own computer](#install-on-windows) below. It takes about 5 minutes.

## Highlights
- **Team chat and voice notes:** the AI finds tasks in the conversation and puts them on a **Task Board**.
- **Fair contribution:** chat, tasks, Git commits and uploaded documents give each member a **fair-share index**.
- **Deadline forecast and grade prediction:** a machine-learning model estimates each student's grade and risk early.
- **Meetings:** attendance and AI minutes, with action items that become tasks.
- **Personal viva:** questions built from each student's own work. The teacher can run an **official viva**.
- **Originality check:** compares documents with other teams' work.
- **Teacher tools:** supervisor dashboard, rubric **grading sheet**, weekly **progress report**, **notifications**.
- **Two languages:** English and Roman Urdu.

## Three ways to run it
| Way | When to use it | Where |
|---|---|---|
| **Live link** | Just look at the finished app | link at the top |
| **Your own computer** | Try it with demo accounts and sample data | [Install on Windows](#install-on-windows) |
| **Your own server (Azure)** | Deploy it online 24/7 | [server/GUIDE.md](server/GUIDE.md) |

**Tech:** FastAPI, SQLite, scikit-learn, React 19, Tailwind CSS 4, Google Gemini, Azure + Caddy.

### If the live link is offline
Anyone can run or host their own copy: see [Host your own copy on Azure](#host-your-own-copy-on-azure-detailed-guide) (about 20 minutes) or [Install on Windows](#install-on-windows) (about 5 minutes).

---

## Install on Windows

### Run from the folder
Double-click **`start-collabiq.bat`**. The first run creates a Python environment (2–5 minutes), asks for the
Gemini key, adds a Desktop icon and opens the app. Data stays in the `backend` folder.

**Demo accounts** (password `Demo@12345`):

| Role | Email |
|---|---|
| Teacher / supervisor (both projects) | `sana@demo.collabiq` |
| CropCare AI: leader, then students | `tayyaba@demo.collabiq` · `bilal@…` · `hira@…` · `usman@demo.collabiq` |
| SmartAttend: leader, then students | `zara@demo.collabiq` · `ahmed@…` · `fatima@demo.collabiq` |

Demo codes:
- **CropCare AI:** team code `DEMO42`, teacher code `TDEMO7`.
- **SmartAttend:** team code `DEMO77`, teacher code `TDEMO8`.

SmartAttend's report deliberately copies two CropCare paragraphs, so the originality check has something to find.

### Gemini (Google AI) — fast and free
CollabIQ always works with its built-in models, but Gemini makes every AI feature smarter:
voice notes, viva questions, Copilot answers and the progress report.

- **Add the key:** paste it at the first setup, or later in the app (*sidebar → AI engine*).
  Get a key at <https://aistudio.google.com/app/apikey>.
- **Speed:** CollabIQ uses the fast **Gemini Flash** models with "thinking" turned off. The *Test speed* button shows the response time.
- **Backup:** if Gemini is busy or the internet is down, every feature falls back to the built-in AI automatically.

> The key is saved **only** on this computer — `backend\.env`.
> It is never sent to the browser.
> **Never upload `.env` to GitHub** (it is already in `.gitignore`), and never show the key in screenshots.

## Host your own copy on Azure (detailed guide)

Use this if the live link above is offline (for example the Azure student subscription ended), or if you want your own team to use CollabIQ online 24/7.
You need: a computer with Windows, macOS or Linux, an email address, and about 20 minutes. No programming is needed: you copy and paste a few commands.
(A shorter Roman Urdu version is in [server/GUIDE.md](server/GUIDE.md).)

### What you will get
- Your own link such as `https://myteam.centralindia.cloudapp.azure.com`, always on, with automatic HTTPS (the padlock).
- A background service that restarts by itself, a nightly database backup (the last 14 are kept), and demo accounts switched off.

### Cost
- **Azure for Students** gives a student 12 months and $100 of credit with a university email, and no credit card. Sign up at <https://azure.microsoft.com/free/students>.
- Without a student email, the normal Azure free account also works (it needs a card for identity). Any other cloud with an **Ubuntu 22.04 / 24.04** server and ports 80 and 443 open also works: skip Step 1 and Step 2.
- When the credit or the subscription ends, the server stops. Download your backup first (Step 8).

### Step 1: Create the server (Virtual Machine)
1. Open <https://portal.azure.com> and sign in. In the search bar type **Virtual machines**, then **Create → Azure virtual machine**.
2. Fill in:

| Field | Value |
|---|---|
| Resource group | Create new, name `collabiq` |
| Virtual machine name | `collabiq` |
| Region | The nearest one that is allowed (for example *Central India*). If you get an error, try another region |
| Image | **Ubuntu Server 24.04 LTS** |
| Size | **B1s** (or B2ats v2 if B1s is not offered) |
| Authentication type | **Password** |
| Username | `azureuser` |
| Password | A strong password. **Write it down** |
| Public inbound ports | Allow selected ports: **SSH (22), HTTP (80), HTTPS (443)** |

3. Click **Review + create**, then **Create**. It takes 2 to 3 minutes. Click **Go to resource** when it is done.

### Step 2: Give the server a name (your link)
1. On the server's **Overview** page, click **Not configured** next to **DNS name**.
2. In **DNS name label** type a short name, for example `myteam-collabiq`, then **Save**.
3. Your server name is now `myteam-collabiq.<region>.cloudapp.azure.com` (for example `myteam-collabiq.centralindia.cloudapp.azure.com`).
   Copy it exactly. In the commands below it is written as `YOUR-DOMAIN`.

### Step 3: Connect to the server
- **Windows:** open **PowerShell** (Start menu). **macOS / Linux:** open **Terminal**.
- Run (use your own domain). The first time it asks *Are you sure...?*, type `yes`, then enter the password from Step 1.
  The password is hidden while you type: that is normal.
```bash
ssh azureuser@YOUR-DOMAIN
```
You are inside the server when the prompt shows `azureuser@collabiq`.

### Step 4: Install CollabIQ
Run these commands one by one on the server. Replace `YOUR-DOMAIN` and `YOUR-EMAIL` (the email you will use to create your CollabIQ account):
```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/tayyaba-mscs26016/CollabIQ.git
sudo bash CollabIQ/server/setup-server.sh YOUR-DOMAIN YOUR-EMAIL
```
- The script asks for a **Gemini API key**. This is optional: press Enter to skip, or paste a free key from
  <https://aistudio.google.com/app/apikey> (the key is hidden while you paste). You can also add it later inside the app (*AI settings*).
- It takes 5 to 10 minutes. At the end it prints a green line: **CollabIQ is running: https://YOUR-DOMAIN**.
- Only the account with `YOUR-EMAIL` (and teacher accounts) can change the Gemini key from the web. The key is stored only on the server (`/var/lib/collabiq/.env`) and is never sent to the browser.

### Step 5: Start using it
1. Open `https://YOUR-DOMAIN`. The first load can take a few seconds while the HTTPS certificate is issued.
2. Click **Register** and create your account with **the same email** as `YOUR-EMAIL`.
3. Create a **New project**. Open **Team → Invite by link**. Send the **student link** to your team and the **teacher link** to the supervisor.
   They open the link, create an account and are added to the project automatically.
4. Demo accounts are switched off on a server, so nobody can use the well-known demo password.

### Step 6: Update to a newer version
```bash
ssh azureuser@YOUR-DOMAIN
cd CollabIQ && git pull && cd ..
sudo bash CollabIQ/server/setup-server.sh YOUR-DOMAIN YOUR-EMAIL
```
Your data is kept; only the app is replaced.

### Step 7: Useful server commands
| Task | Command |
|---|---|
| Restart the app | `sudo systemctl restart collabiq` |
| See if it is running | `sudo systemctl status collabiq` |
| Read the last log lines | `sudo journalctl -u collabiq -n 60 --no-pager` |
| Stop the server to save credit | Azure portal, then the VM, then **Stop**. **Start** it again later; the link stays the same |

### Step 8: Backups
- Every night the database is copied to `/var/lib/collabiq/backups` on the server (the last 14 days are kept).
- **Download them to your own computer** (run this on your computer, not on the server; create the folder `collabiq-backups` first):
```bash
scp azureuser@YOUR-DOMAIN:/var/lib/collabiq/backups/* ./collabiq-backups/
```
  If it says *permission denied*, first run on the server: `sudo chmod -R a+r /var/lib/collabiq/backups`.
- **Restore a backup** on a new or the same server (replace the file name with your backup):
```bash
scp collabiq-backups/collabiq-2026-12-01.db azureuser@YOUR-DOMAIN:~
ssh azureuser@YOUR-DOMAIN
sudo systemctl stop collabiq
sudo cp ~/collabiq-2026-12-01.db /var/lib/collabiq/collabiq.db
sudo systemctl start collabiq
```
  Uploaded files are in the `media-<date>.tgz` backups: unpack one with `sudo tar -xzf media-DATE.tgz -C /var/lib/collabiq`.

### If something goes wrong
| Problem | What to do |
|---|---|
| The link does not open | In Azure, open the VM, then **Networking**, and check that ports **80** and **443** are allowed. Check that the DNS name is typed correctly |
| `ssh` says *connection timed out* | The VM is stopped, or port 22 is closed. Start it in the portal and check **Networking** |
| The script says "CollabIQ did not start" | Run `sudo journalctl -u collabiq -n 60 --no-pager` and read the last lines |
| The browser shows a certificate error for a minute | Wait one or two minutes and refresh: the certificate is still being issued |
| You forgot the VM password | Azure portal, the VM, **Reset password** |
| You can not change the Gemini key in the app | Sign in with the same email you gave the setup script (`YOUR-EMAIL`) |

## Using CollabIQ with a team

### Invite people with a link (easiest)
On an Azure server the two links (students / teacher) are shown straight away. On a laptop:
1. Open your project → **Team** → **Invite by link** → **Create online link**. The first time, CollabIQ downloads
   Cloudflare's small `cloudflared` tool (about 50 MB, no account, no admin rights).
2. Click **Send on WhatsApp** (or **Copy link**). There is one link for students and one for the teacher.
3. They open the link, create an account (or sign in) and are added to the project automatically: no code to type.
4. Keep the laptop on and CollabIQ open. The link changes each time it is started again; **Stop link** closes it.

Only someone using CollabIQ on the laptop itself can start or stop the online link.

### Teacher online (supervisor)
The teacher uses the same online link (or WiFi link) as the team.

1. Open the link and choose **Register → Teacher**.
2. Click **Join a project** and enter the project's **teacher code** (the team leader finds it under *Team*).
3. The teacher now sees the **Supervisor dashboard** (all teams), the **Work log** (what each student did, with
   dates), **Contribution**, **Predictions**, **Grading**, **Milestones** reviews, official **vivas** and the **Progress report**.

### Teammates on the same WiFi
CollabIQ runs on one laptop, and teammates join from their own laptop or phone.

1. Open *AI settings → Use CollabIQ on other devices* and copy the link (e.g. `https://192.168.1.7:8800`).
2. The link is **https**, so the microphone (voice notes, viva) works on their devices too.
3. The first time a teammate opens it, the browser shows a certificate warning. They click *Advanced → Continue*. The certificate is made on your laptop.
4. If Windows Firewall asks about **CollabIQ** (or **Python**), click **Allow** for *Private networks*.
5. Keep the laptop on and the CollabIQ window open while others use it.

---

## Features in detail

| Area | Feature | AI / data science inside |
|---|---|---|
| **Team Chat** | Private group chat per project (English or Roman Urdu), typed or **voice notes** | Speech-to-text (Gemini audio, or the browser's speech recognition as a backup); message classifier; **task detector** that finds *who*, *what* and *by when* ("Bilal tum login page friday tak bana do") and suggests a task card |
| **Task Board** | Kanban with deadlines and overdue / late flags | **AI planner** splits the project into a dated plan |
| **Timeline & calendar** | Gantt chart per member + month calendar of tasks, milestones and meetings | Bars from creation to completion/due date; overdue and "today / deadline" markers |
| **Meetings** | Schedule meetings, mark attendance, type, dictate or **record** notes | **AI minutes**: summary (TF-IDF sentence centrality), decisions, risks and action items (task detector) → one click makes them tasks; Gemini when connected |
| **Notifications** | Bell with unread count + Windows pop-ups: due soon, overdue, new tasks, unread chat, meetings, milestones, reviews, risk alerts | Rules over the live project data, per user and role |
| **Grade & risk prediction** | Each student's likely final grade (with a range) and chance of ending below 50%, with the reasons and a suggestion | **Random forest** (grade) + **logistic regression** (risk) on 9 features; 5-fold cross-validation (risk AUC ≈ 0.92, grade error ≈ ±6) |
| **Files & Git** | Upload PDF, Word, PowerPoint, code, notebooks; import `git log` | Text extraction and chunking, TF-IDF key terms, Git noise filtering, fuzzy name matching |
| **Contribution** | Who did what: fair-share index, weekly activity, flags | Five weighted dimensions, **Gini coefficient**, free-rider / last-minute / inactivity detection |
| **Deadline forecast** | Will the team finish on time? Burndown chart on Overview | Linear-regression velocity + **Monte Carlo simulation** (2,000 runs) → probability of finishing on time and a likely finish range |
| **Originality check** | Highlights report paragraphs that also appear in another team's documents | TF-IDF + **cosine similarity**, plus shared 6-word passages; shows who uploaded first |
| **Progress report** | Weekly or monthly report per student, with risks and next steps → Print / PDF | Facts computed from the data; summary written by Gemini (or a template) |
| **Viva Room** | Practice and official vivas by voice or typing | Retrieval over the student's **own** work, question generation, answer scoring, speech metrics, adaptive follow-ups |
| **Copilot** | Ask "Usman ne kya kaam kiya?" by typing or **mic**, with answers **read aloud** | Grounded Q&A answered only from project data |
| **Work log** | Per-student record, with dates: tasks finished (late or on time), Git commits with files and lines, uploads, work-related chat, meetings attended or missed, milestone submissions, viva results; whole-team table for the teacher | Git identity matching, message classifier, attendance and activity per day |
| **Milestones / Grading** | Submissions, rubric, AI-suggested marks, teacher overrides, CSV export | Contribution factor; cross-check of recorded work vs. viva understanding |
| **Supervisor dashboard** | All teams on one screen: teams at risk, originality, predicted grades, students needing attention | Forecast, similarity and prediction per team |

**Roles.**
- **Students** see their own viva results, grade preview and grade prediction. In the originality check they only see *their* highlighted text, never the other team's document.
- **Team leader** sees everyone, including the flags and teammates' work logs (without their viva results), and can open the progress report.
- In the **Work log**, a student sees only their own record.
- **Teacher** sees everyone and both sides of a match (when supervising both teams), takes official vivas, sets marks, and can open the progress report.

Method details for the report: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

---

## Run from source (developers, any OS)

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                                  # set JWT_SECRET to a long random string
python run.py                                           # http://127.0.0.1:8799 (+ https WiFi link)
```

The ready-built web app is in `frontend/dist`. To change the UI, run `cd frontend && npm install && npm run dev`
(http://localhost:5299, with `/api` proxied to the backend), then rebuild with `npm run build`.

Run the tests with `cd backend && python -m pytest -q` (24 tests).

## Project structure

```
backend/
  run.py           desktop runner: API + web app, app window, https WiFi link (also the .exe entry point)
  setup_gemini.py  first-run Gemini key prompt
  app/api/         auth, projects, collab (chat, voice, tasks), data, viva, copilot, insights, meetings,
                   notifications, aisettings
  app/engine/      nlp, documents, gitlog, contribution, viva, grading, planner,
                   forecast, similarity, report, minutes, predict, gemini
frontend/
  dist/            ready-built app (served by run.py)
  src/pages/       Overview, Chat, Tasks, Timeline, Meetings, Files, Contribution, Predictions, Viva,
                   Copilot, Milestones, WorkLog, Grading, Originality, Report, AISettings, Team, Supervisor
```

**Tech:** FastAPI, SQLite, scikit-learn, NumPy, pypdf / python-docx / python-pptx, cryptography,
React 19, Tailwind CSS 4, Web Speech API, MediaRecorder, and Google Gemini.

## Troubleshooting

- **The window did not open:** look at the log — `%APPDATA%\CollabIQ\logs\collabiq-log.txt`
  or `logs\collabiq-log.txt`.
- **"Port 8799 is used by another program":** close the other CollabIQ window, or restart the laptop.
- **The microphone does nothing:** allow the microphone when the browser asks. On other devices, use the **https** link.
- **"No speech was recognised":** speak a bit closer to the mic. If Gemini is not connected, the browser's own speech recognition (Edge/Chrome) is used.
- **Start fresh with the demo data:** close CollabIQ, delete `collabiq.db` and the `media` folder
  (in the `backend` folder), then open it again.
