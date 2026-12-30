# Inkling

*A small daily dose of tech, and answers from seniors who've been there.*

The tech news that matters for college students, ranked and summarised on a schedule (hourly to every 6 hours), on the web and on Telegram, plus a Q&A where seniors and alumni from every college answer juniors.

> **Status: all 5 phases built**: news engine, users and learn mode, company radar, Ask Community, and polish (Telugu/Hindi, metrics dashboard, tests, docs, demo video).
>
> **Demo video:** [docs/CampusPulse-demo.mp4](docs/CampusPulse-demo.mp4) (1 min 40 s, captioned, recorded with sample data before the app was renamed from CampusPulse to Inkling). Narration script: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).
>
> **Open to every college.** Students and alumni of any college sign up with any email and name their college; the community is shared, with an optional "only my college" setting per question.

![Today's digest](docs/screenshots/home.png)

## What Phase 1 does

1. **Fetches** Hacker News (official API), 5 subreddits (official API via PRAW, or their public RSS feeds when no Reddit keys are set), GitHub trending repos (official search API) and 8 tech-blog / Indian tech-news RSS feeds.
2. **Stores only metadata + a ≤500-char excerpt.** Full articles are never stored or republished; every story links to its source.
3. **Deduplicates** in two layers: normalised URLs (tracking params, `www`, AMP, trailing slashes removed), then embedding similarity (cosine > 0.85) so the same story on HN and Reddit becomes one story.
4. **Ranks** each story: `100 × (0.30 engagement + 0.25 recency + 0.15 source trust + 0.30 student relevance)`. Engagement is log-scaled against the 90th percentile of the same source, so a viral Reddit post doesn't drown HN. Relevance is LLM-scored 0–10 for the top 60 only.
5. **Summarises** the top 30 per run: 3–4 lines + "why this matters for students", as validated JSON (retry once on bad output). Summaries are cached and never regenerated.
6. **Serves** `GET /stories`, `GET /stories/{id}`, `GET /digest/today`, and a Next.js site that shows the top 7.
7. **Telegram bot** sends the top 7 every morning at 08:00 IST.

## What Phase 2 adds

- **Passwordless sign-up and log-in.** Enter your email, get a 6-digit code (hashed, 10-min expiry, 5 tries, 60 s resend cooldown), get a JWT kept in an httpOnly cookie.
- **Sign-up for any college.** Any email works (confirmed by the code); students and alumni pick their college from a list of suggestions or type a new one, which is added. A recognised college email (e.g. `students.amrita.edu`) earns a **Verified student** badge; alumni earn **Verified alumni** with a work-email code or a LinkedIn link an admin approves at `/admin`.
- **Onboarding**, a 3-step wizard: year/branch/campus (or graduation year/company), interests, digest time and language. Builds the profile badge, e.g. `2nd yr · CSE · Amaravati` or `Alumni 2025 · Zscaler`.
- **Personalised digest.** Stories in your interests get +12 rank points and a "For you" tag; no topic may take more than 3 of the 7 slots.
- **Learn cards** on every story: one key concept at beginner / intermediate / advanced, a free resource, a 5–15 minute task and interview talking points. Pre-generated for the top 10 each run, cached forever. LLM resource links must be on a trusted free-learning site *and* pass an HTTP check, or they're replaced with a search link.
- **Weekly quiz**: 5 MCQs from 5 different top stories, one attempt per person, answers and explanations after submitting.
- **Daily streak**: opening the digest on the web or Telegram counts (IST days).
- **Telegram linking**: `/link 123456` with a code from the profile page; linked users get a personalised digest at their own time.

![Story with learn card](docs/screenshots/story_learn.png)

## What Phase 3 adds: company radar

- **36 company pages** (Zscaler, Infosys, Microsoft, TCS, Google...), shared by students of every college. Admins add more from `/admin`; recent stories are tagged immediately.
- **News-to-company matching** on every pipeline run: whole-word, case-sensitive matches of the name or an alias in titles and excerpts ("Meta lays off..." matches, "meta-learning" and "apple pie" don't). Each match is tagged **Hiring**, **Internships**, **Layoffs** or plain news by keyword rules.
- **Company page:** 30-day counters for each update type (tap to filter), the company's news, and a **prep roadmap** of ordered rounds.
- **Roadmaps are community-written:** admins and *verified* alumni whose profile company matches can edit; every save is kept as a revision with author and note, and the author's badge is shown.
- **Follow companies** from the radar, the company page, onboarding (new step) or settings. Followed companies' stories get +15 rank points in your digest, a "For you" tag, and highlighted company chips.
- **Phone navigation:** a bottom tab bar on small screens.

![Company page](docs/screenshots/company_page.png)

## What Phase 4 adds: Ask Community

- **Any verified student or alumnus can ask and answer.** Everyone carries their badge (`3rd yr · CSE · Amaravati`, `Alumni 2025 · Zscaler`).
- **Target filters when asking** (all optional, default "Anyone"): who should answer (anyone / same-year peers / seniors / alumni), year, branch, campus, topic, company, and **only my college** (off by default, so seniors and alumni from every college can answer). **Only matching users are notified** (inbox + Telegram).
- **Ask flow:** write → **similar-question check** (embedding search, shows existing answers first) → **AI rewrite** of vague questions that you accept, edit or skip → choose who answers (with a live "We'll notify: Seniors in CSE at Amaravati") → post. Without an LLM key, a rule-based rewrite uses your year, branch, topic and company.
- **Feed and knowledge base** with the same filters, plus "answered by alumni / students" (e.g. *answers from alumni about Zscaler*).
- **AI search (RAG)** at `/community/search`: retrieves stored answers (respecting filters), writes an answer **only** from them with numbered citations, and links every source. LLM output without valid citations is never shown; it falls back to quoting the answers. If nothing relevant exists: *"No one has answered this yet"* + **Post this as a question**.
- **Inbox:** questions you can answer (unanswered first) and new answers to your questions; unseen count in the header.
- **Telegram:** linked users get matching questions; **replying to the message posts the answer**. Askers get new answers on Telegram too.
- **Recognition:** helpful votes; badges *First Answer*, *Helper* (5 votes), *Top Helper* (20), *Alumni Mentor* (alumni with 5 answers).
- **Safety:** NDA reminders when asking and answering, a report button, NDA reports hide a post immediately and other reasons after 3 distinct reports, and an admin moderation queue (remove / keep).
- **Company pages** now show the community questions tagged with that company, with an "Ask about Zscaler" shortcut.

![Community search answer with citations](docs/screenshots/community_search_answer.png)

### Runs free by default
| Piece | Default (free) | Optional upgrade |
|---|---|---|
| Summaries | Offline extractive summary + keyword category/relevance | Any OpenAI-compatible LLM (OpenAI, Groq, Gemini, Ollama) |
| Embeddings | `fastembed` BAAI/bge-small-en-v1.5, local CPU | OpenAI-compatible embeddings API |
| Reddit | Public subreddit RSS (no vote counts) | Reddit API keys via PRAW (real votes/comments) |

## What Phase 5 adds: polish

- **Telugu and Hindi summaries** on every story, on request: a language switch under each summary. Translations come from the LLM (technical terms kept in English), are checked to actually be in Telugu/Devanagari script (one retry otherwise), and are cached. Linked Telegram users with Telugu or Hindi set get their digest translated. Without an AI key the switch says translation needs one; there's no low-quality offline fallback.
- **Admin metrics dashboard** (`/admin/metrics`, 7/14/30 days): stories per day, duplicates merged, summary time, source health; daily readers, digest open rate, 3+ and 7+ day streaks, quiz participation; questions and answers per day, answer rate, median time to first answer, who answered (seniors / peers / alumni / juniors), knowledge-base size and AI search usage. Every chart has a hover tooltip and a table view.
- **Tests:** 80 backend tests, including the real HTTP path of the LLM client against a fake OpenAI-style response.
- **Docs:** this README, the architecture diagram, screenshots, the demo video and its script.

![Metrics dashboard](docs/screenshots/metrics.png)

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    HN[Hacker News API]
    RD[Reddit API / RSS]
    GH[GitHub search API]
    RSS[Blog & news RSS]
  end
  SCH[APScheduler<br/>every 6 h] --> PIPE
  Sources --> PIPE[News pipeline<br/>fetch → normalise URL → embed<br/>→ dedup → rank → summarise<br/>→ learn cards → company tags]
  PIPE <--> LLM[(LLM API<br/>optional)]
  PIPE <--> EMB[(Embeddings<br/>fastembed / API)]
  PIPE --> DB[(PostgreSQL<br/>+ pgvector)]
  subgraph API[FastAPI]
    NEWS[News & digest]
    AUTH[Auth, OTP, profiles]
    LEARN[Learn cards & quiz]
    RADAR[Company radar]
    COMM[Ask Community<br/>routing · similar · rewrite · RAG]
    ADM[Admin & metrics]
  end
  DB <--> API
  COMM <--> LLM
  API --> WEB[Next.js web]
  API <--> BOT[Telegram bot<br/>digests, questions, replies]
  WEB --> U((Students & alumni))
  BOT --> U
```

## Run it

### Option A: everything in Docker
```bash
cp .env.example .env          # fill in keys you want; all are optional except TELEGRAM_BOT_TOKEN for the bot
docker compose up --build     # db + backend + frontend
docker compose --profile bot up --build   # ...plus the Telegram bot
```
Open http://localhost:3000. The first fetch starts ~20 s after the backend boots. API docs: http://localhost:8000/docs.

### Option B: local, no Docker, no Postgres
Real, live news. No login is needed to read it; the backend fetches fresh news ~20 s after it starts and then every 6 hours (`FETCH_INTERVAL_HOURS`) for as long as it keeps running.

macOS / Linux:
```bash
cd backend
pip install -r requirements.txt
export DATABASE_URL=sqlite:///./dev.db
alembic upgrade head
python -m app.seed                # college, campuses, news sources, companies
python -m app.jobs.run_pipeline   # fetch real news right now (needs internet)
uvicorn app.main:app --reload     # keeps fetching every 6 hours while running

cd ../frontend
npm install && npm run dev        # http://localhost:3000
```
Windows PowerShell: same commands, but set the variable with `$env:DATABASE_URL="sqlite:///./dev.db"` and use `\` in paths.

**Faster website:** `npm run dev` rebuilds each page the first time you open it, which feels slow. For normal use run `npm run build` once (and after every code change), then `npm start`.

**Real login emails (instead of the code on screen):** with a Gmail account, turn on 2-Step Verification, create an *App password* (Google Account → Security → App passwords), then add to `backend/.env` and restart the backend:
```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=the-16-letter-app-password
SMTP_FROM=Inkling <yourname@gmail.com>
```

Fetch again any time with `python -m app.jobs.run_pipeline`. News only stays current while the backend runs, so for always-fresh news, deploy it (see **Deploy**).

Optional, for trying the UI offline only: `python -m app.seed --demo` adds **fictional** sample stories and community posts (links go to example.com). Don't use it with real news.

### Accounts in local development
Without `SMTP_HOST`, sign-up codes are printed in the backend log **and** shown on the sign-up screen (development only). To test as a student, use any address ending in `students.amrita.edu`. Make yourself an admin with `python -m app.make_admin you@...`.

### Telegram bot
1. Talk to [@BotFather](https://t.me/BotFather), `/newbot`, copy the token into `TELEGRAM_BOT_TOKEN`.
2. `cd bot && pip install -r requirements.txt && python bot.py` (with the backend running).
3. In Telegram: `/start` to subscribe, `/today` for the digest now, `/link 123456` to connect your account, `/stop` to unsubscribe.

### Tests
```bash
cd backend && pytest -q     # 84 tests: dedup, ranking, LLM retry, API, auth/OTP, verification, streaks, learn cards, quiz, bot linking, company matching, follows, roadmaps, question routing, inbox, votes/badges, similar check, rewrite, RAG citations, moderation, Telegram answers, translation, metrics
```

## API
| Area | Endpoints |
|---|---|
| News | `GET /stories`, `GET /stories/{id}`, `GET /stories/{id}/translate?lang=te`, `GET /digest/today` (personalised + streak when logged in), `GET /categories`, `GET /status` |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/verify-otp` |
| Profile | `GET/PUT /me`, `POST /me/verify-alumni`, `POST /me/verify-alumni/confirm`, `POST /me/telegram-code`, `GET /options` |
| Learn | `GET /stories/{id}/learn?level=beginner`, `GET /quiz/current`, `POST /quiz/{id}/attempt` |
| Community | `POST /questions/similar`, `POST /questions/rewrite`, `POST /questions`, `GET /questions` (who, year, branch, campus, topic, company, status, answered_by, q), `GET /questions/{id}`, `POST /questions/{id}/answers`, `POST /answers/{id}/helpful`, `GET /inbox`, `POST /community/search`, `POST /reports` |
| Companies | `GET /companies`, `GET /companies/{id or slug}`, `POST/DELETE /companies/{id}/follow`, `PUT /companies/{id}/roadmap`, `GET /companies/{id}/roadmap/revisions` |
| Admin | `GET /admin/metrics?days=14`, `GET /admin/reports`, `POST /admin/reports/{type}/{id}`, `POST /admin/companies`, `PUT /admin/companies/{id}`, `GET/POST /admin/verifications`, `POST /admin/pipeline/run`, `GET /admin/sources` |
| Bot | `/bot/subscribers`, `/bot/link`, `/bot/due`, `/bot/digest/{chat_id}`, `/bot/notifications`, `/bot/answers` (shared-secret header) |

Interactive docs at `/docs`.

## Deploy (Render / Railway)
- **Database:** a Postgres with the `vector` extension (Railway's pgvector template, Neon, or Supabase). The migration runs `CREATE EXTENSION IF NOT EXISTS vector`.
- **Backend:** deploy `backend/` with its Dockerfile; set the env vars from `.env.example`. It listens on `$PORT`.
- **Frontend:** deploy `frontend/` with its Dockerfile; set build arg and env `API_URL` to the backend's public URL.
- **Bot:** deploy `bot/` as a background worker with `TELEGRAM_BOT_TOKEN`, `API_URL`, `BOT_API_TOKEN`, `WEB_URL`.

## Project layout
```
backend/app/
  api/         stories, auth, me, learn, companies, community, bot, admin
  core/        config, db, logging, security (JWT, OTP hashing), portable pgvector type
  models/      news (Source, RawItem, Story...), user (User, UserProfile, Interest, OtpCode,
               VerificationRequest, DigestLog), learn (LearnCard, Quiz, QuizAttempt),
               company (Company, CompanyFollow, StoryCompany, RoadmapRevision),
               community (Question, Answer, HelpfulVote, Report, Notification)
  services/    fetchers/, url_normalize, embeddings, dedup, ranking, categories, llm, summarizer,
               pipeline, otp, email, profile, users, personalize, learn, quiz, companies, community,
               translate, metrics
  jobs/        scheduler (APScheduler), run_pipeline CLI
  prompts/     summarize_story, score_relevance, learn_card, weekly_quiz, rewrite_question, community_answer,
               translate_summary
backend/alembic/   migrations 0001 (news), 0002 (users + learn), 0003 (company radar), 0004 (community), 0005 (polish), 0006 (all colleges)
frontend/          Next.js 15 + Tailwind: Today, Browse, Story + learn card, Quiz, Sign up/Log in,
                   Onboarding, Profile, Admin (server actions; JWT in an httpOnly cookie)
bot/               python-telegram-bot
```

## Design
A graph-paper notebook look: navy ink, one red "pulse" line, and a highlighter colour per category. The masthead pulse is real data: one heartbeat per story, spike height = rank score. Each story page shows **why it ranked where it did** as four bars, so the ranking is never a black box.

| Sign up | Onboarding | Weekly quiz |
|---|---|---|
| ![](docs/screenshots/signup.png) | ![](docs/screenshots/onboarding.png) | ![](docs/screenshots/quiz.png) |
| **Profile** | **Browse** | **Mobile** |
| ![](docs/screenshots/profile.png) | ![](docs/screenshots/browse.png) | ![](docs/screenshots/story_learn_mobile.png) |

## Competitive analysis
| | Scattered sources (HN, Reddit, blogs) | Generic news apps (Inshorts, Google News) | Alumni portals | **Inkling** |
|---|---|---|---|---|
| Student-specific ranking | No | No | n/a | Yes, LLM relevance score |
| Duplicates merged | No | Partly | n/a | Yes, URL + embeddings |
| Learning angle (Phase 2) | No | No | No | Explanations, tasks, interview points |
| Company prep (Phase 3) | Scattered | No | Rarely | Company radar pages |
| Own-college Q&A (Phase 4) | No | No | Yes, rarely used | Filtered, part of a daily habit |

## Before going live (checklist)

1. Set real secrets: `JWT_SECRET`, `BOT_API_TOKEN`, `ADMIN_TOKEN`; `ENVIRONMENT=production` (the API refuses to start with the dev JWT secret).
2. Configure SMTP so OTP emails are sent (codes are never shown on screen in production).
3. Optional: add known student email domains to a college (`colleges.student_email_domains`) so its students get a Verified student badge.
4. Pick an LLM provider (`LLM_*`) for story-specific summaries, learn cards, quiz, rewrite, AI search and translations.
5. Optional: Reddit API keys for real vote counts; `GITHUB_TOKEN` for higher rate limits.
6. Run without `--demo`, create your account, then `python -m app.make_admin you@...`.

## Notes and limits
- Reddit RSS has no vote counts, so subreddit stories rank on recency, trust and relevance until Reddit API keys are added.
- GitHub has no official "trending" API; we use repos created in the last 7 days sorted by stars.
- The `hash` embedder (used if fastembed can't download its model) only merges near-identical headlines.
- Sample data from `--demo` is fictional (including the "Acmecloud" company); never run it in production.
- Question routing runs in Python over all users: fine at small scale; with many thousands of users, move the same filter into SQL or a job queue.
- An NDA report hides a post immediately (safer default); an admin can restore it from the queue.
- Company matching is keyword-based by design (predictable, free). A company name that is also a common capitalised word may need its aliases tuned by an admin.
