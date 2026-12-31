# Database schema

Twelve tables, defined in `app/models.py` with SQLAlchemy 2 typed mappings.
SQLite is the default; any SQLAlchemy URL works, for example
`postgresql+psycopg://user:password@host:5432/research_funding`.

```
users ──┬── research_profiles (1:1)
        ├── publications (1:many)
        ├── saved_searches (1:many)
        ├── subscriptions (1:many)
        ├── notifications (1:many)
        └── analysis_runs (1:many, nullable)

papers ──── grants (1:many, optional link)

patents, technologies   standalone catalogues
audit_log               standalone event trail
```

## users

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| email | string(200) | unique, indexed, lowercased on the way in |
| full_name | string(200) | |
| password_hash | string(300) | PBKDF2-SHA256, 260,000 rounds, salted |
| role | string(30) | `researcher`, `founder`, `innovation_manager`, `admin` |
| institution | string(200) | nullable |
| is_active | boolean | a deactivated account cannot log in |
| created_at | datetime | UTC |

## research_profiles

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users, unique: one profile per user |
| domains | JSON | list of strings |
| keywords | JSON | list of strings, used for recommendations |
| technology_areas | JSON | list of strings |
| organization, department, orcid, website | string | nullable |
| years_experience | integer | 0-70 |
| updated_at | datetime | |

## papers

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| title | string(500) | |
| abstract | text | |
| authors | JSON | list of strings |
| year | integer | |
| venue | string(200) | |
| doi | string(200) | unique, nullable |
| keywords | JSON | list of strings |
| trl | integer | 1-9, nullable until scored |
| citations | integer | default 0 |
| created_at | datetime | |

## publications

A researcher's own output, separate from the shared paper catalogue.

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users, indexed |
| title | string(500) | |
| venue | string(200) | |
| year | integer | |
| doi | string(200) | unique per owner |
| authors | JSON | list of strings |
| citations | integer | default 0 |
| status | string(30) | `published`, `in review`, `draft` |

## patents

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| title | string(500) | |
| assignee | string(200) | used for competitor analysis |
| publication_number | string(100) | unique, nullable |
| year, filing_date | integer, string(20) | |
| classification | string(80) | CPC, for example `H02J3/38` |
| technology_domain | string(120) | |
| abstract | text | |
| keywords | JSON | drives clustering |
| citations | integer | |
| cluster_id | integer | indexed, written by clustering |

## technologies

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| name | string(200) | unique |
| domain | string(120) | |
| description | text | |
| maturity_stage | string(40) | `concept`, `research`, `lab validated`, `prototype`, `pilot`, `operational` |
| adoption_score, growth_score | integer | 0-100 |
| keywords | JSON | |

## grants

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| title | string(500) | |
| funder | string(200) | |
| funder_type | string(80) | `government`, `international`, `accelerator`, `foundation`, `industry` |
| country | string(80) | |
| amount_inr | float | |
| deadline | string(20) | ISO date, parsed where a date is needed |
| eligibility | text | |
| themes | JSON | list of strings, matched against profile keywords |
| url | string(400) | |
| paper_id | integer | foreign key to papers, nullable |

## saved_searches

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users |
| name | string(120) | unique per owner |
| query | JSON | the filter that was saved |

## subscriptions

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users, indexed |
| kind | string(30) | `funding`, `patent`, `technology`, `trend` |
| label | string(120) | |
| keywords | JSON | what to watch for |
| is_active | boolean | |

## notifications

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users, indexed |
| kind | string(30) | matches the subscription that raised it |
| title | string(300) | unique per user, so a re-run updates rather than duplicates |
| body | text | the sentence shown in the dashboard |
| link | string(400) | the API path of the record |
| is_read | boolean | |

## analysis_runs

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | foreign key to users, nullable |
| kind | string(40) | `grant_match`, `patent_clustering`, `innovation_score`, `summary_text`, ... |
| params | JSON | what was asked |
| result_summary | text | a one line result |
| created_at | datetime | |

## audit_log

| Column | Type | Notes |
| --- | --- | --- |
| id | integer | primary key |
| user_id | integer | nullable |
| action | string(80) | `register`, `login`, `role_changed`, `deactivated`, `password_reset_requested` |
| detail | text | |
| created_at | datetime | |

## Notes

- JSON columns store lists of strings. SQLite keeps them as text; PostgreSQL uses
  its own JSON type through SQLAlchemy with no code change.
- Tables are created on start with `Base.metadata.create_all`. A production
  deployment that needs migrations can add Alembic without touching the models.
- `app/seed.py` fills the catalogue tables from `docs/data` when they are empty.
  User tables are never seeded, so the first real account is always the
  administrator.
