# API reference

Base path `/api`. Every route except `/api/auth/register`, `/api/auth/login`,
`/api/auth/password-reset-link` and `/api/health` needs a bearer token:

```
Authorization: Bearer <token from /api/auth/register or /api/auth/login>
```

Errors are JSON: `{"detail": "message"}`. `401` means no or bad token, `403`
means the role is not allowed, `404` a missing record, `409` a conflict,
`422` a validation failure.

## 01 Authentication and roles

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | anyone | Create an account. The first account ever becomes `admin`. |
| POST | `/api/auth/login` | anyone | Returns a token. |
| GET | `/api/auth/me` | any | The caller's account. |
| GET | `/api/auth/users` | admin | All accounts. |
| PATCH | `/api/auth/users/{id}/role` | admin | Change a role. The last admin cannot be demoted. |
| PATCH | `/api/auth/users/{id}/deactivate` | admin | Disable an account. You cannot deactivate yourself. |
| POST | `/api/auth/password-reset-link` | anyone | Issues a reset token. Same response whether the email exists. |

Roles: `researcher`, `founder`, `innovation_manager`, `admin`.

## 02 Research profile

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/profile` | The caller's profile. A new account gets an empty one, not a 404. |
| PUT | `/api/profile` | Create or replace domains, keywords, technology areas, organisation. |
| GET | `/api/profile/completeness` | Percentage filled and the list of missing fields. |
| GET | `/api/profile/publications` | The caller's publications. |
| POST | `/api/profile/publications` | Add one. Duplicate DOI for the same owner is 409. |
| DELETE | `/api/profile/publications/{id}` | Remove one. Someone else's is 404. |
| GET | `/api/profile/history` | Publications per year plus recent analysis runs. |
| GET | `/api/profile/suggest-keywords` | Keywords from the catalogue weighted towards your domains. |

## 02b Papers, insights, summaries, TRL

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/papers` | Add a paper. Duplicate DOI is 409. |
| GET | `/api/papers?q=&year=&venue=&min_trl=&limit=&offset=` | Search and page the catalogue. |
| GET | `/api/papers/{id}` | One paper. |
| PATCH | `/api/papers/{id}` | Replace its fields. |
| DELETE | `/api/papers/{id}` | Admin only. |
| GET | `/api/papers/insights` | Keywords, themes, venues, citations, papers per year. |
| POST | `/api/papers/{id}/score-trl?persist=true` | Score readiness 1-9 with the evidence. |
| GET | `/api/papers/trl/levels` | The nine level labels. |
| GET | `/api/papers/trl/distribution` | Papers per level and the mean. |
| POST | `/api/papers/{id}/summarise?max_sentences=3` | Summary of the paper's abstract. |
| POST | `/api/papers/summarise` | Summary of any text you pass in. |

## 03 Funding discovery

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/funding` | Add a call. |
| GET | `/api/funding?q=&funder=&funder_type=&theme=&country=&min_amount=` | Search the catalogue. |
| POST | `/api/funding/search` | The same filters as a JSON body, including `open_only`. |
| GET | `/api/funding/funders` | Calls and money per funder. |
| GET | `/api/funding/recommendations` | Ranked against the caller's profile themes. |
| POST | `/api/funding/match` | Rank against themes you supply. Returns the reason per score. |
| POST | `/api/funding/compare` | Side by side comparison for a short list of ids. |
| POST | `/api/funding/save` | Save a search under a name. |
| GET | `/api/funding/saved` | The caller's saved searches. |
| DELETE | `/api/funding/saved/{id}` | Remove one. Someone else's is 404. |
| GET | `/api/funding/{id}` | One call. |
| DELETE | `/api/funding/{id}` | Admin only. |

Score out of 100: up to 60 for theme overlap, 20 for being open, up to 20 scaled
by amount, 10 more when the deadline is inside 30 days.

## 04 Research trend intelligence

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/research-trends` | Publication trend, keyword growth, emerging topics, hotspots, domains, citations. |
| GET | `/api/research-trends/emerging` | Topics first seen in the most recent year. |
| GET | `/api/research-trends/hotspots` | Most active topics, weighted by citations. |
| GET | `/api/research-trends/domains` | Activity per domain, where the domain is a paper's first keyword. |
| GET | `/api/research-trends/citations` | Total, mean, median, max and the most cited papers. |

## 05 Patent landscape

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/patents` | Add a patent. Duplicate publication number is 409. |
| GET | `/api/patents?q=&assignee=&classification=&domain=&cluster_id=&year=` | Search. `classification=G16H` matches `G16H80/00`. |
| GET | `/api/patents/{id}` | One patent. |
| GET | `/api/patents/trend` | Filings per year and per technology domain. |
| GET | `/api/patents/competitors` | Holders, their domains, their latest filing. |
| POST | `/api/patents/clusters?threshold=0.18` | Cluster by keyword overlap and store the cluster id. |
| GET | `/api/patents/clusters` | Current clusters. |
| POST | `/api/patents/innovation-map?threshold=0.18` | Bubbles sized by patents and citations. |

## 06 Technology intelligence

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/technologies` | Register a tracked technology. |
| GET | `/api/technologies` | Everything tracked. |
| GET | `/api/technologies/emerging` | Keywords that appear late in the record. |
| GET | `/api/technologies/opportunities` | Topics with research, patents and funding at once. |
| GET | `/api/technologies/{name}` | Maturity, adoption, growth and competitive signals. |

## 07 Innovation scoring

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/innovation-score/weights` | The published model: 30 / 20 / 15 / 20 / 15. |
| POST | `/api/innovation-score` | Score five components. Returns the breakdown. |
| POST | `/api/innovation-score/paper/{id}` | Same, novelty derived from the paper's citations. |
| GET | `/api/innovation-score/portfolio` | Every paper scored and ranked. |

## 08 Commercialization recommendations

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/commercialization?trl=6` | Route, actions, licensing and partnerships for supplied scores. |
| GET | `/api/commercialization/paper/{id}` | Same, built from the evidence around a paper. |
| GET | `/api/commercialization/portfolio` | Route counts across the catalogue. |

## 09 Dashboards

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| GET | `/api/dashboard` | any | Counts, trend, readiness, venues, citations, top grants. |
| GET | `/api/dashboard/researcher` | any | Funding recommendations, trends, publications, patents, scores. |
| GET | `/api/dashboard/startup` | any | Funding and technology opportunities, patents, commercialization. |
| GET | `/api/dashboard/innovation-manager` | any | Portfolio analytics, pipeline, technology and funding analytics. |
| GET | `/api/dashboard/admin` | admin | Users, platform analytics, recommendation monitoring, report list. |
| GET | `/api/dashboard/audit` | admin | Audit log, newest first. |

## 10 Notifications and alerts

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/notifications/subscriptions` | `kind` is `funding`, `patent`, `technology` or `trend`. |
| GET | `/api/notifications/subscriptions` | The caller's subscriptions. |
| DELETE | `/api/notifications/subscriptions/{id}` | Remove one. |
| POST | `/api/notifications/run` | Evaluate active subscriptions. Idempotent: running twice creates nothing new. |
| GET | `/api/notifications?unread_only=true` | Notifications with read counts. |
| POST | `/api/notifications/{id}/read` | Mark one read. |
| POST | `/api/notifications/read-all` | Mark everything read. |

## 11 Reports and export

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/reports?kind=...` | The report as JSON, for preview. |
| GET | `/api/reports/{kind}?format=pdf` | PDF download. |
| GET | `/api/reports/{kind}?format=excel` | Excel download. |
| POST | `/api/reports/generate` | Any kind, any format, as a JSON body. |

Kinds: `funding`, `patent`, `research_trend`, `innovation_intelligence`,
`commercialization`. Formats: `pdf`, `excel`, `json`.
