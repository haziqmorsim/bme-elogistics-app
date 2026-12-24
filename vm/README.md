# BoilerMech Logistics on the company server (AutoPro VM)

The same program as on Vercel, for `https://autopro.boilermech.com/elogistic/`. Nothing in `app/` is a copy: `vm/` only adds what the server needs, and Vercel does not use this folder.

| Folder | What it is |
| --- | --- |
| `backend/run_vm.py` | Starts the program as a Windows service: settings from `.env`, addresses under `/elogistic/`, cookie, health, JSON log |
| `backend/vm_login.py` | The shared login service (`LOGIN_MODE=shared`) |
| `web/`, `build_web.py` | The pages for the server: path in every address, no script inside a page, nothing from the internet. `web/vm_policy.js` lets the pages work under `default-src 'self'` |
| `move/` | Taking the data out of the cloud (on a PC) and into the server, each table and file compared |
| `deploy/` | `web.config`, service, settings template, `setup.ps1` (first time), nightly copy, check |
| `tests/` | `test_vm.py`; `mock_server.py` stands in for the login service, the mail relay and Claude |

## A release

```
python3 vm/build_release.py 1.0.1 <output folder>
```

Needs Python 3.12, `7z` and access to GitHub and PyPI (downloads are pinned by SHA-256). The result is `elogistic-1.0.1.zip` with exactly `frontend\` and `backend\`.

On the server, the first time: `server-setup\setup.ps1`. Every later version, as in the deployment guide, without `-Migrations`:

```
C:\apps\scripts\deploy.ps1 -App elogistic -Zip C:\apps\releases\elogistic\elogistic-1.0.1.zip
```

## Where it differs from VM-REQUIREMENTS.md

1. Python instead of Node.js. Python comes inside the release; nothing is installed on the server.
2. PostgreSQL 17 instead of SQL Server, as the service `elogistic-postgresql` on 127.0.0.1:5433, for this app only. The app's login owns its database, because the program brings its own tables up to date when it starts. `deploy.ps1` cannot back it up: a copy is made every night at 01:40.
3. The security policy is the one of the guide except for one word: `frame-ancestors 'self'` instead of `'none'`, because Jobs and AI Verification are shown inside the app's own first page. Other sites still cannot frame the app. Styles, pictures, scripts and connections come only from the app's own address, without exceptions.
4. IIS serves scripts, styles and pictures; the pages come from the backend, which checks who is signed in first.
5. Until the login service is ready, people sign in with their BoilerMech account (`LOGIN_MODE=own`).
6. Claude through the AI gateway as soon as its token and path are in `.env` (it always goes first). Until then with a key of the app's own, which needs Lee's OK and the firewall open to `api.anthropic.com`.
