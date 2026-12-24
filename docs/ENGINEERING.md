# Going back to an old project

Ezwa began in 2025 as a team training project. It worked. Reading it again with real work
experience, "it works" turned out to be the easy part. This page is the review: what each
angle found, what changed, and how it was measured.

## Backend: what happens on a bad day

| Found | Changed | Proof |
|---|---|---|
| A double click on "Donate" sent two requests and recorded two donations | Each attempt carries an `Idempotency-Key`; a repeat returns the first donation | 12 simultaneous identical requests on Postgres recorded 1 donation |
| "Similar campaigns" computed totals for every candidate, then kept six | Pick the six with a light query, then load totals for those six | 600 ms to 24 ms |
| Search joined tags and needed `DISTINCT` over every column | Tags through a subquery | 426 ms to 15 ms |
| Sorting by "most raised" read the donations table | An index that already contains the amount (`INCLUDE`) | 71 ms to 21 ms |
| The home page ran 16 queries on every visit | Cached under a fingerprint of the data, so nothing has to be invalidated by hand | 3 queries when nothing changed; a new donation still shows at once |
| "Almost there" ranked by money raised, not by how close a campaign is | Ordered by percentage in the database | |
| Rules lived only in Python | `CHECK` and `UNIQUE` constraints | Tests write bad rows directly, and the database refuses |
| One health check | `/healthz` (alive) and `/readyz` (can reach the database) | |

Times are medians of 12 requests on a local Postgres 16 with 2,000 campaigns and 60,000
donations, same machine before and after. A small site won't feel them; a grown one would.

## Security: how it would be attacked

| Found | Changed |
|---|---|
| Sending a made-up `X-Forwarded-For` reset the sign-in limit | Only the header the platform's edge overwrites is trusted |
| A limit per address doesn't see a botnet guessing one account | A second counter per account, cleared by a password reset |
| Sign-up said "this number is already registered" | It no longer reveals who has an account |
| Password reset took longer for real accounts, because the email went out first | Email is sent after the response |
| A leaked database showed phone numbers and birth dates | Encrypted fields; passwords moved to Argon2id |
| `?search=%00` caused a server error on Postgres (SQLite forgave it) | Refused with 400, and CI now tests on Postgres |
| Any image format reached its decoder before being refused | Only JPEG, PNG and WebP decoders are ever loaded |
| The in-memory cache held 300 entries, so an attacker could push their own counter out | 50,000 entries, and one process so counts are exact |

SQL injection was checked too: every filter is tested with classic payloads. The ORM already
bound its parameters, so the tests are there to keep it that way.

## Network: what is between the visitor and the code

- **Who is the client?** Behind a proxy, `X-Forwarded-For` starts with whatever the visitor typed. See `network.py`.
- **IPv6.** One home connection holds 2^64 addresses, so limits count by /64 network, not by address.
- **Headers** set where they apply: HSTS, CSP, COOP, CORP, and `no-store` on personal data.
- **Caching at each hop:** file names with a hash are cached for good (they were cached for 60 seconds), photos for a week, the API never.
- **Logs a SIEM can read.** Events such as `login_failed`, `probe` and `rate_limited` are JSON with Wazuh rules, mapped to MITRE ATT&CK.

## Search: being found

A React app sends the same empty page for every address. Google runs the JavaScript later;
LinkedIn and WhatsApp never do.

| Found | Changed |
|---|---|
| Same title and description on every page | Filled in on the server for each address |
| Pages that don't exist answered `200 OK` | Real 404s |
| `/campaigns/12` | `/campaigns/12-clean-water`, and old links redirect with 301 |
| Sorted and filtered lists competed with each other | One canonical address each |
| No link preview | A picture, title and summary for each campaign |
| No sitemap or robots.txt | Both, with the date each campaign last changed |
| | `/api/` is **not** blocked in robots.txt: Google needs it to render the page. It answers `noindex` instead |
| | The fictional demo campaigns are `noindex`, so nobody looking for real help finds them |

Lighthouse (mobile, median of 3 runs, local production build):

| Page | SEO | Accessibility | Performance | Layout shift |
|---|---|---|---|---|
| Home | 83 to 100 | 97 to 100 | 91 to 91 | 0.002 to 0.002 |
| Discover | 83 to 100 | 95 to 100 | 98 to 98 | 0.002 to 0.002 |
| Campaign | not comparable: demo campaigns are `noindex` on purpose | 97 to 97 | 93 to 99 | 0.148 to 0.000 |

## Decided against

- **Redis, a job queue and a second worker.** The free server has 512 MB. The code reads `REDIS_URL` when the day comes.
- **Structured data for donations.** Google has no rich result for crowdfunding, so only breadcrumbs and the site name are marked up.
- **Encrypting email addresses.** Sign-in looks them up on each attempt. The trade-off is written down in SECURITY.md.
