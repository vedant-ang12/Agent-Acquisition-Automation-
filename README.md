# AtlasIQ Verify

Finds study-abroad agencies in a city and collects their name, website, email and phone number.
Leads are stored in Supabase and can be checked with Google Places (which may be billed). No AI model is used.

## First-time setup

1. In Supabase, open SQL Editor, paste `sql/schema.sql` and press Run.
2. Fill in `.env`.
3. To bring old data, copy your old `data` folder here and run `python -m tools.migrate` once.

## Install (once)

Install Python 3.10 or newer from https://www.python.org, then run in this folder:

    python -m pip install -r requirements.txt

## Start

Windows: double-click `start.bat`
Mac or Linux: `sh start.sh`

Or run `python -m app.server` and open http://127.0.0.1:8000

## Use

1. Enter the city (Mumbai is the default) and how many leads you want (default 50).
2. Press **Find leads**. The app keeps searching until it has that many leads, or it has used every search.
3. Watch the progress bar, the live log and the speed panel.
4. Press **Export CSV** to download the leads. It opens in Excel.

A lead is a website that uses study-abroad wording and shows a usable email or phone number. Sites that only offer IELTS or visa help, sell their own courses, or show no contact are left out.

## Speed panel

Shows the time for the current or last run, the seconds per lead, the average time to download a website, the average time for the rules check, and how the total time split between them. Each run is also saved to `data/speed/speed_runs.csv`.

## Files

| File | Job |
|---|---|
| `app/server.py` | Serves the dashboard |
| `app/config.py` | Cities, search wording, speed settings and the agency rules |
| `app/finder/` | Searches the web, reads websites and decides which are agencies |
| `app/verify/` | Google Places check, score and price settings |
| `app/storage/` | Supabase: saves leads and remembers checked websites |
| `web/index.html` | The screen |
| `tools/` | `check_google.py` tests the Google key, `migrate.py` copies old data |
| `sql/schema.sql` | Database tables |
| `data/skip_domains.txt` | Websites never to check, one per line |

## Notes

- Results depend on what the web search returns. If every search has been used and the target is still not reached, the app says so and stops. Run it again later, or try a nearby city.
- Already-checked websites are skipped on the next run, so repeated runs find new agencies.
- Check each lead before contacting anyone, and follow the rules that apply to you, such as India's Digital Personal Data Protection Act 2023.
- This runs on your own computer. Do not expose it to a network.

## Free checks (current version)

- Personal mailboxes (gmail, yahoo and similar) are never used as an agency's contact. They are listed under "To check".
- Broken endings such as `name@agency.gmail` are refused.
- Numbers that count up or down (such as 9876543210) are treated as placeholders.
- Phone numbers are checked with the `phonenumbers` library when installed.
- Email domains must accept mail (DNS check, when `dnspython` is installed). Addresses on domains that take no mail are dropped.
- Toll-free numbers are kept, but marked "To check".

Install the new packages once: `python -m pip install -r requirements.txt`
