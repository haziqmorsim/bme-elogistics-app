# BoilerMech Logistics on the company server (AutoPro VM)

The same program as on Vercel, for `https://autopro.boilermech.com/elogistic/`. Nothing in `app/` is a copy: `vm/` only adds what the server needs, and Vercel does not use this folder.

| Folder | What it is |
| --- | --- |
| `backend/server.js`, `backend/src/` | The backend: Express on 127.0.0.1. Settings (zod), session cookie, sign-in callback of the login service, health, request log (pino), SQL Server (`mssql`), and passing requests on to the Python program |
| `backend/engine.py` | The Python program (`app/`) as `server.js` starts it: on a port of 127.0.0.1 chosen at each start, answering only with the key of that start |
| `backend/vm_login.py` | User management with the shared login service |
| `backend/db/migrations/` | The tables, as numbered files for `sqlcmd` |
| `auth/` | The shared login service of the server (127.0.0.1:3090, database `auth_db`): sign-in, activation, one-time codes, the calls of the apps, and an admin screen at `http://127.0.0.1:3090/admin` that is not reachable through IIS |
| `ai-gateway/` | The AI gateway of the server (127.0.0.1:3100): the only place with the Claude key. `POST /v1/messages` as Claude's own, with a token for each app; `tools/register-app.js` adds an app |
| `web/`, `build_web.py` | The pages for the server: path in every address, no script inside a page, nothing from the internet. `web/vm_policy.js` lets the pages work under `default-src 'self'` |
| `move/` | Taking the data out of the cloud (on a PC) and into the server, each table and file compared; `make_database.py` makes the database and its login |
| `deploy/` | `web.config`, service, settings template, `setup.ps1` (first time, all three services), nightly copy, check; `platform/` has `deploy.ps1` and `rollback.ps1` of the guide |
| `tests/` | `backend.test.js`, `auth.test.js`, `ai-gateway.test.js` (`node --test`), `test_vm.py`; `mock_server.py` stands in for the login service, the mail relay and Claude |

## A release

```
python3 vm/build_release.py 1.0.1 <output folder>
```

Needs Python 3.12, Node.js 22 or later, `7z` and access to GitHub, npm and PyPI (downloads are pinned by SHA-256). The result is `elogistic-1.0.1.zip` with exactly `frontend\` and `backend\`.

On the server, the first time: `server-setup\setup.ps1`. Every later version, as in the deployment guide, without `-Migrations`:

```
C:\apps\scripts\deploy.ps1 -App elogistic -Zip C:\apps\releases\elogistic\elogistic-1.0.1.zip
```

A release with a change of the tables has a new numbered file in `backend/db/migrations/`: add `-Migrations 002-....sql`.

## How a request goes

```
Browser -> IIS (/elogistic) -> server.js on 127.0.0.1 -> engine.py (the Python program), started and stopped by server.js
                                 |                         |
                                 +---- SQL Server 1433 ----+
```

`server.js` looks up the session in the database on every request and refuses the API without one. The Python program then checks the person's rights, as it always did, also on every request. `app/backend/db_mssql.py` puts the program's statements into SQL Server's words; the login of the app may only read and write rows.

## Where it differs from VM-REQUIREMENTS.md

1. The work itself (jobs, invoices, reading PDFs and scans) stays in Python, behind the Express backend. Python comes inside the release; nothing is installed on the server for it. It talks to SQL Server through Microsoft's `mssql-python`.
2. The security policy is the one of the guide except for one word: `frame-ancestors 'self'` instead of `'none'`, because Jobs and AI Verification are shown inside the app's own first page. Other sites still cannot frame the app.
3. IIS serves scripts, styles and pictures; the pages come from the backend, which checks who is signed in first.
4. A person's rights have levels (none, view, edit) per part of the app and a role for the approvals, kept in this app's database for each person.
5. A password that came over from the old system is kept as argon2id over its old PBKDF2 value, and becomes a plain argon2id at the person's next sign-in. So nobody has to choose a new password for the move.

## Another app on this server

1. Login service: admin screen > Apps > Register an app. Its token goes into `AUTH_SERVICE_TOKEN` of that app.
2. AI gateway, only if the app uses Claude: in `C:\apps\ai-gateway`, as administrator, `node --env-file=.env tools\register-app.js app2 --models claude-haiku-5-5`. It writes the token for `AI_GATEWAY_TOKEN`. The gateway needs no restart.

## Uptime Kuma

`https://autopro.boilermech.com/elogistic/api/health`, `http://127.0.0.1:3010/elogistic/api/health`, `http://127.0.0.1:3090/health` and `http://127.0.0.1:3100/health`, each with the keyword `"status":"ok"`.
