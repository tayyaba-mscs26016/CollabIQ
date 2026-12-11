# How CollabIQ works

CollabIQ combines two ideas:
- **TeamScore** measures who did what in a team project.
- **VivaMate** is an AI examiner that questions each student on their own part.

Both run on the project's own data: chat, tasks, Git history and uploaded files.
Every number shown in the app can be traced back to that evidence.

```
 chat + voice notes ─┐                         ┌─> Contribution analytics (fair-share index, Gini, flags)
 task board ─────────┤                         ├─> Deadline forecast (regression + Monte Carlo)
 git log ────────────┤                         ├─> Originality check (TF-IDF cosine + shared passages)
 uploaded files ─────┼─> cleaning & features ──┼─> Grade & risk prediction (random forest + logistic regression)
 meeting notes ──────┘                         ├─> Meeting minutes (centrality summary, decisions, action items → tasks)
                                               ├─> Viva Room (retrieval → questions → scoring)
                                               ├─> Progress report (facts → Gemini summary) ─> PDF
                                               ├─> Timeline / calendar + notifications
                                               └─> Grading (rubric × contribution factor + viva) ─> CSV
```

## 1. Data collection and cleaning

| Source | What is extracted | Cleaning |
|---|---|---|
| **Chat** | sender, time, text | Each message is classified as task / progress / technical / planning / question / social using an English + Roman Urdu cue-word lexicon. Only work messages count. |
| **Tasks** | assignee, status, due date, completion time | On-time vs. late completions; overdue detection |
| **Git log** | author, email, date, files, lines added/deleted | Merges are skipped. Lock files, build output and binaries are filtered out. Lines are capped at 800 per commit and log-scaled (`log1p`) so huge auto-generated commits don't dominate. UTF-16 and BOM exports from PowerShell are handled. |
| **Files** | text from PDF / DOCX / PPTX / code / notebooks | Text is split into ~140-word chunks (30-word overlap) for retrieval. TF-IDF picks the key terms. |

**Identity resolution.** Git author names such as `tayyaba-s <tayyabasaeed.dev@gmail.com>` are matched to team members.
- The matcher compares names and email user names with fuzzy string similarity (`difflib`).
- Each match comes with a reason, e.g. "similar email name (87%)".
- The team can correct any match by hand.

**Task detection from chat.** A message becomes a task suggestion when it has three parts:
- An action cue, e.g. *bana do, likh do, kar dena, please … by*.
- An assignee: a mentioned member, or the sender for "main … kar lungi".
- A deadline, if there is one: *kal, parson, friday, 20-12, 15 tarikh*.

The student confirms, edits or dismisses the suggestion. Nothing is added without a human.

## 2. Contribution analytics

Each member gets an **index** per dimension:

> index = member's share of the team total × team size  (1.0 = exactly an equal share, capped at 2.0)

| Dimension | Weight | Built from |
|---|---|---|
| Delivery | 30% | completed tasks (on-time ones count more) |
| Code | 25% | cleaned, log-scaled changed lines |
| Documents | 10% | uploaded files (1 + log of word count per file) |
| Collaboration | 20% | work-related chat, progress updates, tasks created |
| Consistency | 15% | share of project weeks active, penalised for last-minute bursts |

- The **Fair-Share Index** is the weighted mean of these indices.
- If a dimension has no data for the whole team, it is dropped and the other weights are renormalised.
- **Team balance** uses the **Gini coefficient** of the indices: 0 means perfectly equal, and higher means more uneven.

**Flags** start a conversation; they are not accusations:

| Flag | Rule |
|---|---|
| Free-rider risk | index < 0.5 |
| Last-minute | > 50% of a member's activity in the final 20% of the project time (at least 6 activities) |
| Inactive gap | ≥ 14 days with no activity, in projects at least 28 days long |
| Missed deadlines | 2 or more late or overdue tasks |

## 3. AI viva examiner

1. **Context retrieval.** The query is built from the student's focus terms, work areas and own commit paths.
   - Chunks are ranked by TF-IDF cosine similarity (scikit-learn).
   - Chunks from the student's own files get a +0.35 boost, so questions are about *their* part.
2. **Question generation.** With a Gemini key, the LLM writes questions from the retrieved text in JSON mode.
   - Without a key, a built-in generator writes questions from functions in their code, techniques found in their documents, and their tasks.
   - Each question stores a reference passage and key points.
3. **Answer scoring** (0–10) = 0.6 × correctness + 0.25 × depth + 0.15 × clarity.
   - Correctness combines similarity to the reference with coverage of the key points.
   - Depth looks at answer length and specific details such as numbers and technique names.
4. **Speech metrics** come from the browser's Web Speech API: words per minute, filler words (*umm, like, matlab*), long pauses and start latency.
   - These combine into a fluency score.
5. **Adaptive follow-up.** A weak answer (< 6/10) triggers up to two follow-up questions.
6. **Summary.**
   - *Understanding* is the difficulty-weighted average score; grade bands are A ≥ 80, B ≥ 65, C ≥ 50, D ≥ 35.
   - The summary also lists weak topics and practice tips.
   - In an official viva, the teacher can add their own questions and override any score.

## 4. Fair grading

The default rubric (editable) is: Proposal 10, Mid 20, Final 30, Viva 25, Individual contribution 15.

- **Team items:** each student gets *team mark × contribution factor*, where factor = clamp(0.6 + 0.4 × index, 0.6, 1.1).
  - A student with an equal share gets the full team mark.
  - Nobody loses more than 40%.
- **Viva:** taken from the official viva understanding score.
- **Contribution:** full marks at index ≥ 1.0, scaled below that.
- **Cross-check:** compares contribution with viva understanding and puts each student in one of four groups:
  - contributed and understands;
  - contributed but couldn't explain;
  - understands but contributed little;
  - low on both.

  It shows the teacher where to ask more questions.
- The teacher's typed marks always override the AI suggestion. The sheet exports to CSV.

## 5. Voice notes

1. **Recording.** The browser records the student with MediaRecorder (up to 2 minutes). It converts the audio to 16 kHz mono WAV, so the file is small. While recording, the browser's own speech recognition shows a live transcript.
2. **Transcription.** The backend sends the audio to Gemini (Flash, "thinking" off for speed), which writes down English or Roman Urdu in Latin script. If Gemini is not connected or fails, the browser transcript is used instead. Very short or silent clips are rejected.
3. **Same pipeline as typed chat.** The transcript is classified and passed to the **task detector**. A voice note like "Hira tum report ka intro kal tak likh do" becomes a suggested task card.
4. **Storage.** The audio is saved under `backend/media/voice/<project>/`, and teammates can replay it.

## 6. Deadline forecast

- **Velocity:** the number of tasks completed per day over the last 28 days. A least-squares line (NumPy `polyfit`) fitted to the cumulative completions gives the trend in tasks per week.
- **Monte Carlo:** 2,000 simulated futures. Each one resamples the team's real daily completions (bootstrap) until the open tasks reach zero. This gives:
  - **P(on time):** the share of runs that finish before the deadline;
  - **likely finish range:** the 20th–80th percentile finish dates.
- **Status:** on track (≥ 75%), at risk (≥ 40%), likely late, stalled (no recent completions), overdue or done.
- **Burndown chart:** open tasks over time, with a dashed projection and the deadline line.

## 7. Originality (copy) check

- **Passages:** every prose document (PDF, Word, PowerPoint, text) is split into passages of about 140 words. Code files are skipped, because shared boilerplate is normal.
- **Two signals:**
  - TF-IDF on words and word pairs, compared with **cosine similarity**;
  - the share of the passage made of **identical runs of 6 or more words**. This catches a copied paragraph hidden inside a longer passage.

  Score = the larger of the two.
- **Levels:** similar ≥ 45%, heavy overlap ≥ 60%, near copy ≥ 80%. *Originality* = the share of words not in a matching passage. The check also reports which team uploaded its version first.
- **Privacy:** students see only their own highlighted text. A teacher sees both sides only when they supervise both teams. A match is a reason to look closer, not proof of copying.

## 8. Progress report

- **Facts:** computed from the data for the chosen period (7, 14 or 30 days):
  - tasks finished, commits and lines, files, work messages;
  - per-student activity and quiet members;
  - overdue and upcoming tasks, the next milestone;
  - the forecast and the Gini balance.
- **Narrative:** Gemini writes a short summary and three recommendations from **only those facts**. Without Gemini, a template writes them.
- **Output:** the report prints cleanly, or saves as a PDF from the browser's print dialog. Only the team leader and the teacher can open it.

## 9. Meetings and AI minutes

- **Record:** a meeting has a title, time, agenda, attendance and notes. Notes can be typed, dictated
  (browser speech recognition) or recorded and transcribed by Gemini. Attendance feeds the prediction model.
- **Built-in minutes (no internet):**
  - *Summary* — the notes are split into sentences, turned into TF-IDF vectors, and the sentences most similar
    to all the others (highest cosine centrality) are kept, in their original order.
  - *Decisions* — sentences with cues such as "agreed", "decided", "final kar", "tay hua".
  - *Risks* — lines starting with "Risk:", "Concern:", "Masla:" or containing cues like "delay", "blocker".
  - *Action items* — the same task detector as Team Chat finds *who*, *what* and *by when*
    ("Hira tum formatting 11 tareekh tak kar do"); lines that name several people are treated as decisions.
- **With Gemini:** the notes and the member list are sent with strict JSON instructions; owners are matched
  back to real members. If Gemini fails, the built-in method is used.
- **Action items → tasks:** one click creates a task (source "From meeting"); it cannot be added twice.

## 10. Grade and risk prediction (machine learning)

- **Question:** early in the project, which students are likely to end with a low grade, and why?
- **Features (9, per student):** fair-share index, task completion rate, on-time rate, overdue tasks,
  weekly consistency, last-minute share of work, longest inactive gap, latest viva score, meeting attendance.
  Missing values (e.g. no viva yet) use a typical value and are marked "no data yet".
- **Training data — honest limitation:** a new tool has no labelled past results. The models are trained on
  a **simulated cohort of 2,000 FYP students** whose hidden effort and skill drive both their activity and
  their grade, with noise. The simulation rules are in `engine/predict.py`, so anyone can check them.
  When a department has real past grades, the same pipeline can be retrained on them.
- **Models:**
  - grade → **random forest regressor** (160 trees); the likely range is the 15th–85th percentile of the trees;
  - risk of ending below 50% → **logistic regression** on standardised features
    (high ≥ 50 %, watch ≥ 20 %).
- **Validation (5-fold cross-validation on the simulated cohort):** risk AUC ≈ 0.92, accuracy ≈ 86 %,
  grade mean absolute error ≈ 6 points, R² ≈ 0.70.
- **Explanations:** for each student, every feature's contribution is *coefficient × standardised value*;
  the largest ones are shown as "raises risk" / "lowers risk", with a plain-language suggestion.
- **Use:** an early-warning signal for a conversation, never a grade. Students see only their own prediction;
  the teacher sees the whole team.

## 11. Timeline, calendar and notifications

- **Timeline:** a Gantt chart grouped by member — each bar runs from the task's creation to its completion
  (or due date), coloured by member, with overdue bars outlined; milestones and meetings sit on their own row
  with "Today" and "Deadline" lines. The calendar shows the same items by month.
- **Notifications** are computed on each request from the live data, per user and role: tasks due within
  48 hours, overdue tasks, new tasks assigned to you, unread chat, meetings in the next 24 hours, milestones due
  within 7 days without a submission, submissions to review (teacher), teammates' overdue work (leader) and
  high-risk students (teacher). Read status is stored per user. The app checks every minute and shows a Windows
  notification when it is in the background (if allowed).

## 11b. Work log (what each student did)

- **Endpoint:** `GET /api/projects/{id}/worklog?member_id=` builds one dated list per student from the stored data:
  tasks completed (marked *late* when finished after the due date) and tasks created, Git commits (matched to the
  student with the same identity mapping as the Contribution page; hash, files and capped line count), uploaded
  files, work-related chat messages (the message classifier drops social chat), past meetings attended or missed,
  milestone submissions with marks and feedback, and finished vivas.
- **Summary:** counts per student (tasks done/open/overdue/late, commits, lines, files, work messages, meeting
  attendance, submissions, active days, last active day, best viva score) and activity per day for the last 8 weeks.
- **Who sees what:** the teacher sees every student; the team leader sees every student but not their viva
  results; a student sees only their own log.

## 12. Desktop app and installer

`backend/run.py` runs the API and the ready-built web app in **one Python process**:
- `http://127.0.0.1:8799` for this computer;
- `https://<wifi-ip>:8800` for teammates, with a self-signed certificate made on first run. HTTPS is needed because browsers only allow the microphone on secure pages.

It opens the app in an Edge/Chrome **app window** (no tabs or address bar) with its own profile. When that window closes, both servers stop.

**Installer.** `build-installer.bat` freezes `run.py` and all libraries into `CollabIQ.exe` with
**PyInstaller** (`installer/collabiq.spec`, windowed, ready-built web app included), then **Inno Setup**
(`installer/collabiq.iss`) makes `CollabIQ-Setup.exe`:
- per-user install in `%LOCALAPPDATA%\Programs\CollabIQ` (no admin rights), Start Menu and Desktop icons,
  uninstaller;
- an optional, hidden-text page for the Gemini key, written only to `%APPDATA%\CollabIQ\.env`;
- the installed app keeps its database, voice notes, certificates and logs in `%APPDATA%\CollabIQ` and
  creates a random `JWT_SECRET` on first start.

## 13. Privacy and safety

- There is no WhatsApp import. Chat is private to the team and its supervisor.
- Students see only their own viva results, grade preview and grade prediction.
  - Teammates' flags are visible only to the team leader and the teacher.
- Passwords are hashed with PBKDF2, and the API uses JWT tokens with rate limiting on login.
- The Gemini key lives only in the server's `.env` file (`%APPDATA%\CollabIQ\.env` or `backend/.env`). The AI settings page shows only its last 4 characters, and only a teacher or someone on the host computer can change it.
- The originality check never shows another team's text to students.
