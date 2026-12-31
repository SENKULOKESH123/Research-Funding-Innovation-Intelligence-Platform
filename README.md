# Research Funding & Innovation Intelligence Platform

Built during the **Infosys Springboard Virtual Internship 7.0 (Batch 3)**.

A platform that answers three questions a researcher or a small institution
cannot answer cheaply on their own: which funding calls fit my work, how mature
is this technology, and who else is patenting in this space.

Twelve FastAPI modules behind JWT authentication with role based access control,
a browser dashboard with no build step, PDF and Excel export, an alert system,
and a demo dataset that loads on first start so nothing is a blank page.

**67 documented API paths. 109 tests. MIT licensed. CI runs on every push.**

## The problem

Answering "where should we apply" or "is anyone else filing on this" normally
means weeks of reading listings and abstracts by hand. This platform does the
reading with transparent heuristics and shows the reasoning, so a number can be
defended in a review meeting rather than taken on trust.

## What it does

| Module | What it covers |
| --- | --- |
| 01 authentication | Register, login, HS256 JWT, four roles, admin role changes, deactivation |
| 02 research profile | Domains, keywords, technology areas, publications, academic history, completeness |
| 02b papers and insights | Paper catalogue with search and paging, keyword extraction, themes, summaries, TRL |
| 03 funding discovery | Funding calls, search, eligibility matching, ranked recommendations, comparison, saved searches |
| 04 research trends | Publication trend, keyword growth, emerging topics, hotspots, domain activity, citation analytics |
| 05 patent landscape | Patent search, clustering, trend, competitor analysis, innovation map |
| 06 technology intelligence | Maturity, adoption, growth, emerging technologies, opportunity radar |
| 07 innovation scoring | Weighted model: novelty 30, patents 20, maturity 15, market 20, funding 15 |
| 08 commercialization | Route recommendation, productization actions, licensing, partnership suggestions |
| 09 dashboards | Researcher, startup, innovation manager and admin views |
| 10 notifications | Subscriptions for funding, patent, technology and trend alerts, with read tracking |
| 11 reports | Five report kinds as PDF, Excel or JSON |

Roles: **researcher**, **founder**, **innovation_manager**, **administrator**.
The first account registered on a fresh database becomes the administrator.

## How the analysis works

Everything is a readable heuristic with the reasoning attached, not a black box.

**Grant matching** (`app/services/grants.py`) scores a call out of 100: up to 60
for theme overlap with your research, 20 for being open, up to 20 scaled by the
amount, and 10 more when the deadline is inside 30 days. The reasons come back
with the score, so a response reads:

```
"matches themes: microgrid, solar", "90 days left to apply", "funding 25.0 lakh INR"
```

**TRL scoring** (`app/services/trl.py`) derives readiness from evidence in the
record instead of asking someone to pick a number. "Deployed" and "production"
push a paper to 9, "pilot" and "field trial" to 7, "prototype" to 6. Citations
raise a floor when independent work has replicated it.

**Patent clustering** (`app/services/patents.py`) builds a term set per patent
from keywords and title, then merges the most similar clusters while Jaccard
similarity stays above a threshold. No scikit-learn, no embeddings: for hundreds
of patents this is fast, deterministic, and easy to explain when asked.

**Innovation score** (`app/services/scoring.py`) is the weighted model from the
internship specification:

```
Innovation Score = Research Novelty 30%
                 + Patent Strength 20%
                 + Technology Maturity 15%
                 + Market Potential 20%
                 + Funding Relevance 15%
```

Every response includes the per component contribution, the top driver and the
weakest input, so you can see why a score came out where it did.

**Commercialization** (`app/services/commercial.py`) maps readiness to a route:
proof of concept to research collaboration, laboratory validation to sponsored
validation, prototype to pilot and licensing, qualified system to productization
or startup, with the matching actions, licensing advice and partnership list.

**Summaries** (`app/services/summariser.py`) are extractive by default, picking
the sentences that carry the most frequent content words. If `OPENAI_API_KEY` is
set an LLM summary is requested and the extractive one kept as a fallback.

## Quick start

Requirements: Python 3.11 or newer. SQLite is the default database; no server to
install.

```bash
git clone https://github.com/SENKULOKESH123/research-funding-platform.git
cd research-funding-platform
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open **http://127.0.0.1:8000/** for the dashboard, or
**http://127.0.0.1:8000/docs** for the interactive API documentation.

The demo dataset in `docs/data` (8 papers, 7 funding calls, 8 patents,
6 technologies) loads on first start. Set `SEED_ON_START=0` for an empty
database, or run `python -m app.seed` by hand.

### With Docker

```bash
docker compose up --build
```

The API is then on port 8000 with the same demo data.

### Configuration

Copy `.env.example` to `.env`. The settings that matter:

| Variable | Default | What it does |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./research_funding.db` | Any SQLAlchemy URL, e.g. PostgreSQL. |
| `SECRET_KEY` | `dev-secret-change-me` | Signs the JWT tokens. Change in production. |
| `TOKEN_TTL_MINUTES` | `120` | Token lifetime. |
| `CORS_ORIGINS` | `*` | Allowed browser origins. |
| `SEED_ON_START` | `1` | Load the demo dataset when the tables are empty. |
| `OPENAI_API_KEY` | empty | Optional, enables LLM summaries. |

## Using it

1. Open the dashboard and create an account. The first account is the
   administrator.
2. Fill in your research profile: domains and keywords. Recommendations use
   these themes.
3. **Funding** shows matching calls, with the score and the reason for it.
4. **Patents** runs clustering and the competitor view.
5. **Innovation score** scores an idea on the five weighted components and asks
   for a commercialization route.
6. **Alerts** subscribes to a topic and raises notifications when matching
   records exist.
7. **Reports** exports any of the five report kinds as PDF or Excel.

### A worked example

With the demo data loaded and a profile of `solar`, `microgrid`:

```
GET /api/funding/recommendations
```

returns the Solar Microgrid Demonstration Grants at the top with score 80.0 and
the reasons `matches themes: microgrid, solar`, `90 days left to apply`,
`funding 25.0 lakh INR`. Scoring an idea at 80 / 40 / 60 / 70 / 50 gives 62.5,
band "early stage", top driver "Research novelty", weakest "Funding relevance".

## Tests

```bash
pip install -r requirements.txt
pytest -q
```

109 tests across 7 files, run against a throwaway SQLite database created fresh
per test:

| File | What it covers |
| --- | --- |
| `tests/test_auth.py` | Registration, first-account admin rule, tokens, role changes, deactivation, reset |
| `tests/test_profile.py` | Profile upsert, completeness, publications, ownership, keyword suggestions |
| `tests/test_funding.py` | Search, filters, matching scores, recommendations, comparison, saved searches |
| `tests/test_trends.py` | Trend aggregation, emerging topics, hotspots, patent search, clustering, maps |
| `tests/test_scoring.py` | The weighted model exactly, bands, novelty, commercialization routes, technology intelligence |
| `tests/test_dashboard.py` | All dashboards, alert subscriptions and notifications, PDF and Excel export |

`pytest -q` should end with `109 passed`.

## Project layout

```
research-funding-platform/
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ main.py              FastAPI factory, mounts every module and the dashboard
â”‚   â”œâ”€â”€ models.py            User, ResearchProfile, Paper, Publication, Patent,
â”‚   â”‚                        Technology, Grant, SavedSearch, Subscription,
â”‚   â”‚                        Notification, AnalysisRun, AuditLog
â”‚   â”œâ”€â”€ schemas.py           Request models and validators
â”‚   â”œâ”€â”€ seed.py              Loads docs/data on first start
â”‚   â”œâ”€â”€ core/                config, database session, password hashing and JWT
â”‚   â”œâ”€â”€ api/                 One file per module
â”‚   â””â”€â”€ services/            grants, trends, patents, technology, scoring,
â”‚                            commercial, reports, insights, trl, summariser
â”œâ”€â”€ frontend/                index.html, styles.css, app.js (no build step)
â”œâ”€â”€ docs/
â”‚   â”œâ”€â”€ API_REFERENCE.md     Every route
â”‚   â”œâ”€â”€ DATABASE_SCHEMA.md   Tables and relationships
â”‚   â”œâ”€â”€ MODULE_1_AUTHENTICATION.md
â”‚   â””â”€â”€ data/                Demo dataset
â”œâ”€â”€ tests/                   109 tests
â”œâ”€â”€ .github/workflows/ci.yml Compile check, JS syntax check, pytest
â”œâ”€â”€ Dockerfile
â”œâ”€â”€ docker-compose.yml
â””â”€â”€ requirements.txt
```

## Documentation

- [`docs/API_REFERENCE.md`](./docs/API_REFERENCE.md) - every endpoint, who may call it, what it returns
- [`docs/DATABASE_SCHEMA.md`](./docs/DATABASE_SCHEMA.md) - the twelve tables
- [`docs/MODULE_1_AUTHENTICATION.md`](./docs/MODULE_1_AUTHENTICATION.md) - the authentication module in detail
- `AI_Research Funding & Innovation Intelligence Platform.pdf` - the internship specification this was built against
- `/docs` and `/redoc` on a running server - generated API documentation

## Design decisions worth defending

- **SQLite by default, any SQLAlchemy URL in production.** A reviewer can run
  this in one command. PostgreSQL needs only `DATABASE_URL`.
- **Heuristics over models for the analytics.** A score you cannot explain is a
  score nobody will act on. Every number comes with its reasons.
- **Hand written JWT and PBKDF2 in `app/core/security.py`.** HS256 signing and
  260,000 round PBKDF2 are short enough to read in one sitting, and the tests
  cover tampering, expiry and the role guard.
- **The dashboard is plain JavaScript.** No npm install, no build step, no
  bundler version to rot. Three files served by the same FastAPI process.
- **Alerts are idempotent.** Running the alert pass twice creates nothing new,
  so it can be scheduled safely.
- **Reports are built in memory.** Nothing is written to disk on the server.

## Contributing

1. Create a branch: `git checkout -b feature/your-feature`
2. Make the change and add tests
3. Run `pytest -q` and `node --check frontend/app.js`
4. Open a pull request describing what changed and why

## License

MIT. See [LICENSE](./LICENSE).

---

**Author:** Senku Lokesh Â· **Version:** 1.0.0
