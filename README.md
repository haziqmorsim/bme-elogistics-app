# BoilerMech Logistics

An internal web system for Boilermech's logistics team. It reads supplier invoices and quotations (PDF, Excel,
Outlook e-mail, pictures), checks invoice charges against the agreed quotation, keeps the history of past prices,
and runs the approval workflow (User → Manager → COO) with e-mail notifications.

## What it does

| Area | In short |
|---|---|
| **Quotation workspace** | Build a comparison sheet of up to 6 suppliers. Import a supplier's quote from PDF / Excel / `.msg` / picture with the *Supplier Quote Aligner*. Manager approval → waits for the invoice → finalized and locked when the COO approves the invoice. |
| **Historical Price Check** | Compares a quoted rate with documented past (ACTUAL) charges on the same fee, route, billing unit and equipment. |
| **Invoice Intelligence** | Scans supplier invoices (text PDFs and scans), reads every fee line, proves the amounts against the printed totals and imports them into the Journey. |
| **AI Verification** | Checks an invoice line by line against its quotation, collects explanations for differences, and runs the User → Manager → COO review. Approved lines can be added to the Journey. |
| **Journey / Insights / Land transport** | The fee ledger, charts and the Excel land-transport register. |
| **Accounts** | Sign-in, registration with approval, invitations, roles (User, Manager, COO, Admin, View only). |
| **E-mail** | Approval and account e-mails, sent through a Microsoft Power Automate flow (set up in *Admin → E-mail notifications*). |

## Folder layout

```
README.md                    this file
START_HERE_WINDOWS.bat       double-click to start the system on Windows
index.py, vercel.json        cloud deployment (Vercel Python runtime) — see "Deploy on Vercel"
pyproject.toml, vercel_ocr/  its libraries and its own Tesseract OCR
Dockerfile                   the container set-up (any Docker host)
app/
  server.py                  web server (http://127.0.0.1:18765)
  pg_launcher.py             safe start-up: checks the .env files (or Environment Variables) and the database first
  START_HERE_WINDOWS.bat     the real Windows starter (the one at the top calls it)
  requirements.txt           Python packages
  .env.*.example             templates for the private settings files
  backend/                   the Python modules
    invoice_*.py             reading and checking supplier invoices
    quot*.py, quote_*.py     quotations, supplier quotes, historical prices
    ocr_*.py                 OCR (Tesseract / Windows OCR)
    access_control.py, email_*.py, workflow_notify.py   accounts, e-mail, approval notifications
    onedrive_store.py                                   invoices and Excel in OneDrive (Power Automate flow)
    cloud_store.py, hosted_transfer.py                  storage bucket; big files on the cloud host
  web/                       the pages (HTML, JavaScript, CSS, pictures) — the only folder sent to the browser
  data/                      company data files (placeholders on GitHub — see "Company data files")
  SUPABASE_MIGRATION/        database migration helpers
  tests/
    python/                  Python regression tests (synthetic data only)
    javascript/              JavaScript regression tests (Node.js)
    fixtures/                sample files the tests read
  RUN_ALL_TESTS.py           runs every test
docs/
  CHANGELOG_zh.txt           full change history and user guide (Chinese)
```

## Requirements

- Windows 10/11 (the system also runs on Linux / macOS with `python app/pg_launcher.py serve`)
- Python 3 (tested with Python 3.13)
- A Supabase (PostgreSQL) project — the database already holding BoilerMech's data
- Tesseract OCR for pictures and scanned PDFs. `START_HERE_WINDOWS.bat` uses the Tesseract already installed on the
  PC; when there is none it falls back to Windows' own OCR, and only if that fails installs Tesseract once with `winget`.
- OneDrive for Business with a Power Automate (Premium) flow for invoices and Excel, and Cloudflare R2 (or any
  S3-compatible storage) for quotations, photos and the program's own files

## Setup

### 1. Private settings (`.env` files)

The passwords and keys are **not in this repository** and must never be committed. They live in two files in the
`app` folder:

| File | Needed | What it holds |
|---|---|---|
| `app/.env.supabase.postgres` | yes | Supabase database URL, Supabase secret key, R2 storage keys |
| `app/.env.ai` | for the AI | the Claude (or Gemini) key and the model names |

Nothing else is needed. `app/.env.postgres` (older versions) may be deleted once `.env.supabase.postgres` is filled in;
`app/.env.mail` is written by the system itself. The addresses of the two Power Automate flows (e-mail, OneDrive storage)
are entered on *User Management* and kept encrypted in the database.

**If you already run the system on a PC**, copy the two files from the `app` folder there.

**Otherwise** create them from the templates:

```
copy app\.env.supabase.postgres.example app\.env.supabase.postgres
copy app\.env.ai.example                app\.env.ai
```

and fill in the values:

- `BOILERMECH_DATABASE_URL` — Supabase → **Connect** → **Session pooler** (URL-encode special characters in the
  password, e.g. `@` → `%40`)
- `SUPABASE_SECRET_KEY` — Supabase → Project Settings → API Keys → secret key (`sb_secret_…`)
- `BM_STORAGE_*` — Cloudflare R2 → bucket → API token (endpoint, bucket, key ID, secret)

The e-mail settings file (`app/.env.mail`) is created by the system itself when an administrator saves
*Admin → E-mail notifications*; the Power Automate flow URL is stored there encrypted.

### 2. Company data files

Supplier invoices, quotations and the audited fee ledger are company data and are **not in this public
repository**. The files of the same name here are empty placeholders so the code starts. The real data lives in the
Supabase database and R2 storage; the original files are in your existing BoilerMech folder:

the files in `app/data/` (`bm_company_data.js`, `Audited_Fee_Data.json`, `project_number_mapping.json`,
`invoice_number_mapping.json`, `V39A_*.csv`, `V42A_*.json`, `V45A_*.json`, `quotation_lcl2026_payloads.json`,
`quotation_source_payloads.json`) and the folders `invoice_pdf_storage/`, `invoice_sources_pending_review/`,
`quotation_source_evidence/`, `excel_source_library/` (in `app/`).

Copy them into the same places to have the full set on a new PC. `web/excel_unified_records.js` is rebuilt from the
database when the server starts.

### 3. Start

Double-click **`START_HERE_WINDOWS.bat`**. The first start installs the Python packages
(`app/requirements.txt`) and checks OCR; the browser opens at <http://127.0.0.1:18765> when the server answers.
Keep the window open while you use the system.

Settings you can add as environment variables: `BM_PORT` (default 18765), `BM_HOST` (default 127.0.0.1),
`BM_PUBLIC_URL` (address used in e-mail links), `TESSERACT_CMD` (path to `tesseract.exe`).

## Deploy on Vercel

Since 1C58 the top folder deploys on Vercel's **Python runtime** (`vercel.json` → Flask preset, `index.py`): the same
server answers every request, and the function is paused as soon as a request is answered. (A container stays alive —
2 GB billed — for 5 minutes after every request and takes one request at a time, which used up the Hobby plan's
360 GB-Hrs a month.) Tesseract OCR comes with the program (`vercel_ocr/`): Claude reads scanned pages first, and when
Claude is not used (the month's pages used, busy, error) Tesseract reads them, as on the PC.
The container set-up is still there (`Dockerfile`, `app/vercel.json`): any Docker host, or Vercel with Root Directory = `app`.

1. **Vercel → Add New → Project → Import** this GitHub repository. Framework preset: **Flask** (set by
   `vercel.json`). Leave Build / Output settings empty. Root Directory: the top folder.
2. **Settings → Environment Variables** (Production + Preview) — copy the values from your own `.env` files:

   | Name | Value |
   |---|---|
   | `BOILERMECH_DATABASE_URL` | Supabase → Connect → **Session pooler** URL (same as in `.env.supabase.postgres`) |
   | `SUPABASE_SECRET_KEY` | Supabase → Project Settings → API Keys → secret key (`sb_secret_…`) |
   | `BM_PUBLIC_URL` | the Vercel address, e.g. `https://boilermech.vercel.app` (links in e-mails) |
   | `BM_STORAGE_*` | Cloudflare R2, for quotations, photos and the program's files (without them: Supabase Storage) |

   The e-mail (Power Automate) settings are read from the database, so nothing else is needed for e-mail.
3. **Deploy.** The first start downloads the company data files and the Excel library from the storage bucket.

**Company data on the cloud.** GitHub holds code only. The cloud server gets the company files from the storage
bucket: start the system **once on the PC** (with `SUPABASE_SECRET_KEY` in `.env.supabase.postgres`). The PC
sends the invoice PDFs, quotation files, the Excel library and the data files (`app/data/…`) to the
bucket when it starts (the start-up window shows `[Startup] Cloud files (Supabase Storage): … sent`). After that,
Vercel picks them up on every start, and files added on the PC reach it within 10 minutes.

**Big files.** Vercel accepts at most 4.5 MB per request and per answer. On the cloud host the pages send any
file over 4 MB straight to the storage bucket (Supabase Storage needs no extra set-up; for Cloudflare R2 allow
`PUT` from your Vercel address in the bucket's CORS policy), and answers over 4 MB are gzipped or handed out as a
10-minute signed download link. Up to 50 MB per file.

**Plan limits.** One request may run 300 s on the Hobby plan (800 s on Pro). Very long OCR runs (a 40-page scan
with many pictures) can need Pro; split such a file, or scan it on the PC. Cloud instances stop after a few idle
minutes; the first page after that takes some seconds while the server starts.

## OCR

- Text PDFs are read directly; pictures and scanned pages use Tesseract (or Windows OCR as a fallback).
- Every invoice is proven against its printed totals; lines that cannot be proven are shown as *Not proved yet*.
- Quotation pictures are read several ways and the reading that adds up to the printed total is used. The import
  dialog shows which OCR engine was used.

## Ask AI (Claude, or Gemini for free)

Ask AI answers with **Claude** (Anthropic) when an API key is set; without a key it answers with the built-in
engine as before.

**Free option:** set `GEMINI_API_KEY` instead (a key from <https://aistudio.google.com/apikey>, Google account, no
card). Ask AI then uses Google's free-tier Gemini models (`gemini-3.8-flash`, then `gemini-3.6-flash` /
`gemini-3.5-flash-lite` when a daily limit is reached) with the same record tools, without web search. Free-tier
limits are per day; when they are used up Ask AI falls back to the built-in engine until the next day. On the free
tier Google may use the questions and the records sent to improve its products and people may read them — use the
paid Claude key for confidential data. When both keys are set, Claude answers (`BM_AI_PROVIDER=gemini` forces Gemini).

1. Get a key in the Claude Console: <https://platform.claude.com> → **Settings → API keys** (buy credits and set a
   monthly spending limit under **Settings → Billing / Limits**).
2. **Vercel:** Settings → Environment Variables → `ANTHROPIC_API_KEY` = your key, then redeploy.
   **PC:** copy `app/.env.ai.example` to `app/.env.ai` and put the key after `ANTHROPIC_API_KEY=`; restart.
3. Optional: `BM_AI_MODEL` (default `claude-sonnet-5-6`; `claude-haiku-5-5` is cheaper, `claude-opus-5-6` the
   strongest), `BM_AI_EFFORT` (`low` / `medium` (default) / `high` — how long Claude thinks before answering) and
   `BM_AI_WEB=0` to turn off Claude's web search for public information (web search must also be allowed for the
   organisation in the Claude Console; without it Ask AI simply answers without searching).

How it works: Claude never sees the database. It asks read-only tools (`app/backend/ai_tools.py`) that return short
summaries of fees paid, price history, projects, quotations, invoice reviews, packing lists and journey stages — only
the modules the signed-in person may open. Figures come from those tools, sums from an exact calculator, and every
record cited in an answer is a button that opens it. The question and the records found are sent to Anthropic to
write the answer.

## E-mail (Power Automate)

1. In Power Automate (account with Premium), create a flow: **When an HTTP request is received** → **Send an email
   (V2)** with To `triggerBody()?['to']`, Subject `triggerBody()?['subject']`, Body `triggerBody()?['html']` →
   **Response 200**.
2. In BoilerMech: *Admin → E-mail notifications*, paste the flow URL, save, and send a test e-mail.

Every e-mail is sent by the flow's mailbox (autopro) to the people it is for; what was sent stays in its Sent Items. New registrations are announced to that
mailbox (not to each administrator's own mailbox); administrators approve them in *User Management*.

## Invoices and Excel in OneDrive (Power Automate)

Invoice PDFs are kept in the company's OneDrive: autopro → *Operations Excellence / Logistic Pdf*. Each Excel workbook of
the Land to Land library is copied there too (the system keeps reading its own copy). Quotations, evidence, signed work
orders, photos and the program's own files stay in the storage bucket.

BoilerMech uses its own small flow for this; the steps, with texts to copy, are on *User Management → OneDrive storage*.
Paste the flow's HTTP URL there and press **Save and test**. Then:

1. **Copy them to OneDrive** copies the invoices and workbooks saved before. Nothing is removed.
2. **Remove the old copies** removes each old invoice copy only after the file in OneDrive was read back and is the same.

A file that OneDrive cannot take at that moment is kept in the bucket and copied by the daily call. Invoices in the folder
may be renamed or moved within the same OneDrive, but not deleted or changed: BoilerMech checks each one against its
fingerprint. When the database password is changed, enter both flow addresses again (they are encrypted with it).

## Tests

```
cd app
python RUN_ALL_TESTS.py
```

Python tests are in `app/tests/python/`, JavaScript tests (Node.js) in `app/tests/javascript/`, sample files in
`app/tests/fixtures/`. Tests use synthetic data only. Tests that create or delete records run only with
`BM_V157A_DB_TESTS=1` and must only be pointed at a **test** database, never the live one.
A few tests check the company's own records; on a copy without the company data files (this GitHub repository)
they are reported as *skipped*.

## Security

- Never commit `.env` files, `.env.mail`, invoices, quotations or any other company document. `.gitignore`
  blocks the `.env` files.
- If a key or password was ever shared outside the team, rotate it in Supabase / Cloudflare.
- The server listens on 127.0.0.1 only unless `BM_HOST` is set.

## Troubleshooting

- **`max clients reached in session mode`** — the Supabase *session* pooler (port 5432) has only 15 places for all
  computers together. The system now uses the *transaction* pooler (port 6543) automatically; restart with this
  version. (`BM_DB_SESSION_MODE=1` switches back to the session pooler.)

| Problem | What to do |
|---|---|
| `Missing .env.supabase.postgres` | Copy the file into `app/` (see *Setup*). |
| `.env.postgres and .env.supabase.postgres target different databases` | Delete `app/.env.postgres` (not needed any more). |
| `PostgreSQL schema incomplete` | The database URL points to an empty database. Use BoilerMech's Supabase project. |
| OCR not ready | Install Tesseract OCR (English) or set `TESSERACT_CMD`; text PDFs still work without it. |
| Browser does not open | Open <http://127.0.0.1:18765> yourself; check the black window for errors. |

The full history of changes is in [`docs/CHANGELOG_zh.txt`](docs/CHANGELOG_zh.txt).
