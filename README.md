# Ascenia Agent Acquisition

Ascenia Agent Acquisition is a local dashboard for finding study abroad and overseas education agencies, collecting publicly listed business contact details, and checking selected leads against Google Places. Website discovery and classification use search results and written rules; the app does not use an AI model.

The dashboard runs on your computer at `http://127.0.0.1:8000`. Leads and search progress are stored in Supabase. Google Places checks are optional and may incur charges after the free request allowance on your Google project.

## What the app does

1. Searches the web for agencies in a city or country using multiple search phrases and configured nearby areas.
2. Opens candidate agency websites and up to six useful pages, prioritizing contact and about pages. If enabled, Playwright can render pages that need JavaScript to show contact details.
3. Applies rules to decide whether a website appears to be a study abroad agency and whether it has a usable email or phone number. It filters directories, duplicates, course sellers and unrelated businesses.
4. Saves results to Supabase. A search target counts only leads with status **Found**. Other outcomes can still appear for review.
5. Lets you check Found leads against Google Places, review the evidence, and mark a lead approved or rejected.
6. Exports the visible lead list as a CSV file that can be opened in Excel.

Results come from public search results and website content. Check each business and its contact details yourself before relying on a lead.

## Requirements

- Python 3.10 or newer
- A Supabase project
- An internet connection
- A Google Places API key if you want to authenticate leads

The app uses `ddgs` for web search and Playwright with Chromium for JavaScript-rendered pages. It also uses `phonenumbers` and `dnspython` for additional contact checks. The app can start without the optional contact-check libraries; without Playwright, pages that rely on JavaScript may not expose their contact details.

## First-time setup

### 1. Create the Supabase tables

1. Create or open a project in Supabase.
2. Open **SQL Editor** and create a new query.
3. Paste the complete contents of [`schema.sql`](schema.sql) and run it.
4. In the Supabase project settings, copy the project URL and a server-side secret key. Keep the secret key private. Do not put it in browser code or commit it to Git.

The schema creates the tables for leads, duplicate memory, search progress and Google Places usage. It is safe to run again because it uses `CREATE TABLE IF NOT EXISTS`.

### 2. Create the local environment file

In the project root, make a file named `.env` and add:

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_SECRET_KEY=YOUR_SUPABASE_SECRET_KEY
GOOGLE_PLACES_KEY=YOUR_GOOGLE_PLACES_API_KEY
GOOGLE_DAILY_LIMIT=100
```

Replace the example values. `GOOGLE_PLACES_KEY` is only needed for Google checks. `GOOGLE_DAILY_LIMIT` is an optional per-day cap for this app; it defaults to `100`. The app reads `.env` when it starts, so restart the app after changing it.

`.env` is excluded from Git. Do not share its contents.

### 3. Install and start

**Windows:** double-click `start.bat`. The script installs Python dependencies, installs Chromium for Playwright, and starts the app.

**macOS or Linux:** from the project folder, run:

```sh
sh start.sh
```

The first start may take a while while packages and Chromium are installed. Once the server starts, open `http://127.0.0.1:8000` if a browser does not open automatically. Keep the terminal window open while using the dashboard. Press `Ctrl+C` in that window to stop the server.

To install manually instead, run:

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m app.server
```

On macOS or Linux, use `python3` if `python` does not point to Python 3.

## Full dashboard flow

### Find leads

1. Open the dashboard’s **New search** panel.
2. Enter a city or a supported country. The default is Mumbai. Country searches expand through configured states and cities; known city searches include nearby areas. Search coverage is configured in `app/config.py`.
3. Enter the target number. The default is 50; the maximum is 10,000.
4. Select **Find leads**. The app runs search queries in rounds, reads new websites, checks their content and contact details, and saves each result as it goes.
5. Follow **Progress**, **Activity** and **Speed**. Select **Stop** to stop after the current website finishes.

The first search uses the configured phrases and student-style queries. If it does not reach the target, the app can continue with another run using new wording. Search progress is saved per city in Supabase. Already checked sites and duplicate contact details are remembered, so a later run can continue discovery without repeatedly adding the same agency.

Search providers can rate limit or temporarily stop responding. The app tries configured providers and retries some failures. If the run ends before reaching the target, check the Activity log and try again later.

### Understand lead statuses

- **Found**: the website passed the study abroad agency rules and has a qualifying business email or phone. These leads count toward the requested target and can be checked with Google Places.
- **Review**: the result needs a person to inspect it, for example because it appears to be a platform, visa/immigration firm or another uncertain category.
- **Outside**: the site may be relevant, but the available evidence did not confirm an office in the requested city.
- **Duplicate**, **Unreachable** or other skipped outcomes: the app records why a candidate was not added as a new Found lead. They do not count toward the target.

Select a row to inspect the website, contacts, source pages and flags. Use the status filters and search box to narrow the displayed leads.

### Authenticate leads with Google Places

1. Select **Authenticate** in the top bar.
2. Review the Google request and cost panel. Cost estimates come from `app/verify/places_settings.json`; Google Cloud Billing is the source of actual charges.
3. Select **Authenticate all** to check eligible Found leads. The check searches Google Places by agency name and city, then compares the result’s website or phone with the lead. One Places request is made per lead.
4. Review the Google profile, matching evidence and score. A confident match to an operational business is marked **verified**; other results need review.
5. Use the lead controls to mark a lead **approved** or **rejected**. Those decisions are stored in Supabase.

Google checks require a valid key, the Places API enabled for the Google project, and any billing or quota configuration required by Google. The app stops when its configured daily request limit is reached. Google may also apply its own quotas and pricing. Check current settings in Google Cloud before running a large batch.

### Search, export and clear

- Use the table search and status filters to find a lead.
- Select **Export CSV** to download all leads currently shown by the app, including the website, location, status, stage, email, phone, address, flags, source page and check time. The download includes all matching records, even when the table is showing only its first 300 rows.
- **Delete all leads** hides leads without an authentication stage from the dashboard. It does not erase Supabase rows or clear the app’s duplicate memory and saved search progress. Approved, rejected or otherwise staged leads remain available.

## Configuration

| File | Purpose |
|---|---|
| `schema.sql` | Supabase tables and row security setup; run once in Supabase SQL Editor |
| `requirements.txt` | Python packages used by the search and website checks |
| `app/config.py` | Search phrases, supported places, nearby areas, filters and search limits |
| `app/verify/places_settings.json` | Estimated Google Places price and monthly free-request count used in the dashboard |
| `app/finder/` | Web search, page download and agency/contact classification |
| `app/verify/` | Google Places matching and evidence score |
| `app/storage/` | Supabase reads and writes, duplicate memory and CSV export |
| `web/index.html` | Local dashboard interface |
| `tools/check_google.py` | Sends one test request to Google Places |
| `tools/migrate.py` | Optional one-time import from supported legacy local data files |
| `data/speed/speed_runs.csv` | Run timing history shown by the Speed panel |
| `data/skip_domains.txt` | Optional domains to skip, one per line (create this file if needed) |

## Troubleshooting

- **Supabase setup message:** check `SUPABASE_URL` and `SUPABASE_SECRET_KEY` in the root `.env`, verify the schema was run, then restart the app.
- **Google key message or rejected request:** check `GOOGLE_PLACES_KEY`, confirm Places API access and billing/quota settings in Google Cloud, then restart.
- **Playwright or Chromium error:** run `python -m playwright install chromium` in the project folder.
- **No search results or provider errors:** check the internet connection and Activity log, then retry later. Search services may temporarily limit requests.
- **Port already in use:** stop the other process using port 8000 or start with a different `PORT` value, such as `PORT=8001` on macOS/Linux. On Windows PowerShell, use `$env:PORT='8001'; python -m app.server`.
- **A contact is missing or incorrect:** inspect the source pages in the lead details. Websites may change their content, block automated requests or list outdated details.

## Data and safe use

The dashboard binds to `127.0.0.1` and is intended for use on your own computer. Do not expose it directly to a public network. Supabase stores lead records and search/check history; keep the project secret key private. Exported CSVs and Supabase records may contain business contact information, so store and use them appropriately. Confirm each lead before contacting anyone and follow the laws and rules that apply to you.
