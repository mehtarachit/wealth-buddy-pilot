# Run Wealth Buddy on your own computer

This takes about 10 minutes the first time. Everything runs on your machine with synthetic demo
data. Nothing is sent anywhere.

## 1. Install the tools (once)

| Tool | Needed for | Get it |
|---|---|---|
| **Python 3.14** (recommended; 3.11+ works) | Engine, API, app | Windows cmd: `winget install --id Python.Python.3.14 -e`, or [python.org/downloads](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"** |
| **Git** | Downloading the code | [git-scm.com/downloads](https://git-scm.com/downloads) |
| **VS Code** (recommended) | Editing, running and debugging | [code.visualstudio.com](https://code.visualstudio.com/) |
| Rust (optional) | The independent Rust cross-check | In cmd, from the repo folder: `scripts\install_rust.cmd` (installs Rust with the GNU toolchain, so no Visual Studio Build Tools are needed). Everything else works without it |

To check your tools, open a terminal (on Windows, use PowerShell) and run:

```
python --version      # Windows: py -3.14 --version  -> should show 3.14.x (3.11+ works)
git --version
```

## 2. Get the code

```
git clone https://github.com/mehtarachit/wealth-buddy-pilot
cd wealth-buddy-pilot
```

## 3. Dry run: one command that checks everything and starts the app

**macOS / Linux / Git Bash:**
```
bash scripts/dry_run.sh
```

**Windows Command Prompt (cmd):**
```
scripts\dry_run.cmd
```
Later, to start the app again without re-testing: `scripts\run.cmd`

**Windows PowerShell:**
```
powershell -ExecutionPolicy Bypass -File scripts\dry_run.ps1
```

The dry run goes through six steps:
1. It checks your Python, Git and Rust.
2. It creates a private `.venv`, installs the engine and the API, and builds the web app.
3. It runs the engine tests. Expect `125 passed`.
4. It runs the API tests. Expect `10 passed`.
5. With Rust installed, it runs the Rust tests and the Python-vs-Rust cross-check. Expect `0 mismatches`.
6. It runs one survival test in the terminal, then starts the app.

When you see `Uvicorn running on http://127.0.0.1:8000`, open these links:

- **App:** http://127.0.0.1:8000 (it redirects to `/app/`)
- **API docs (try every endpoint):** http://127.0.0.1:8000/docs

Press `Ctrl+C` to stop. Next time, `bash scripts/run.sh` (or the VS Code task) starts the app straight away.

## 4. Using VS Code

1. Go to **File → Open Folder** and choose `wealth-buddy-pilot`. Accept **Install recommended extensions**.
2. Go to **Terminal → Run Task → "Setup (venv, Rust build, web build)"**. You only need this once.
3. Press `Ctrl+Shift+P`, choose **Python: Select Interpreter**, and pick the one in `.venv`.
4. On the **Run and Debug** tab (`Ctrl+Shift+D`), choose **"API + app (uvicorn, debug)"** and press **F5**. Then open http://127.0.0.1:8000. You can set breakpoints anywhere in `engine/wb_calc/` or `api/wb_api/`.
5. In the **Testing** tab (the flask icon), click ▶ to run all the engine and API tests.
6. **Terminal → Run Task → "Test: everything"** runs every suite, including the Rust cross-check.

Useful files to open first:
- `engine/wb_calc/data/households/*.json`: the 12 demo families.
- `engine/wb_calc/data/scenarios.json`: the crisis scenarios.
- `engine/wb_calc/data/assumptions.json`: every default.
- `docs/ENGINE.md`: how the engine works.

## 5. Or run it in the browser with Codespaces (nothing to install)

On the repo page, go to **Code → Codespaces → Create codespace on main**. Setup runs automatically,
which takes about 3 minutes. Then run `bash scripts/run.sh` in the terminal and open the forwarded
port 8000 when VS Code offers it.

## 6. What to try in the app

1. **Survival test** (the first screen): this is the Rao family under a severe hypothetical AI-sector correction. Read the verdict, the chart and the "What happens" panel.
2. Switch **Severity** to *Extreme*. The verdict changes to "Survives with sacrifices (G1)", meaning the family gets through only by drawing on EPF.
3. Change **Family** to *Shaikh household* (gig workers with small savings). Most crises now fail. Look for the first essential to break and the "extra cash needed" figure.
4. Under **Add a second shock**, add *Medical emergency* starting in month 4 on top of a job loss.
5. Click any cell in the **Every crisis, every severity** table to open that run.
6. **Money Check** tab: start from a persona such as *Kapoor family, Nariman Point* or *Priya, startup engineer*, or choose *Blank: just me* and fill in your own details. Add crypto as units × price, a business with turnover and tonnes sold, parents in the hometown, kids' school type, and answer the six risk questions. The results explain why money doesn't stay, liquidity, diversification, your risk profile and every family member's life stage. **Run the survival test on it** sends the same family to the crisis test.
7. **Household** tab: change an amount, such as raising savings or adding health cover. Your edit saves as "my copy" in this browser, and the survival test updates. You can export it as JSON or import your own.
8. **Planning tools** tab: EMI, goal SIP, emergency fund, retirement corpus and life cover.

## 7. Command line and API (optional)

```
# activate the environment first:  macOS/Linux: . .venv/bin/activate    Windows: .\.venv\Scripts\Activate.ps1
cd engine
python -m wb_calc.cli households
python -m wb_calc.cli matrix kulkarni-pune
python -m wb_calc.cli run joshi-jaipur sandwich_squeeze extreme
python -m wb_calc.cli money-check p3-agarwal-steel-raipur
```

These calls go to the API with a demo key:

```
curl -s http://127.0.0.1:8000/v1/households -H "X-API-Key: wbdemo_re02-rao-bengaluru"
curl -s -X POST http://127.0.0.1:8000/v1/households/re02-rao-bengaluru/survival-tests -H "X-API-Key: wbdemo_re02-rao-bengaluru" -H "Idempotency-Key: try-1" -H "Content-Type: application/json" -d "{\"scenarios\":[{\"template\":\"unemployment\",\"case\":\"severe\"}]}"
```

The easiest way to try the API is http://127.0.0.1:8000/docs. Open an endpoint, click **Try it out**, and paste a key from `/v1/demo-keys` into the `x-api-key` field.

## 8. Local → Dev → Prod

| Environment | Where | How it gets there | Footer shows |
|---|---|---|---|
| **Local** | http://127.0.0.1:8000 | `scripts\dry_run.cmd` / `bash scripts/dry_run.sh` | Environment: LOCAL |
| **Dev** | https://mehtarachit.github.io/wealth-buddy-pilot/dev/ | push to the `develop` branch | Environment: DEV |
| **Prod** | https://mehtarachit.github.io/wealth-buddy-pilot/ | merge `develop` into `main` | Environment: PROD |

Every push runs the full tests first, and nothing deploys if a test fails. The release steps from cmd are:

```
git checkout develop
git pull
REM ...make a change, then run it locally:
scripts\dry_run.cmd
git add -A
git commit -m "describe the change"
git push                         &  REM -> deploys DEV in about 3 minutes (see the Actions tab)
REM check https://mehtarachit.github.io/wealth-buddy-pilot/dev/ , then promote:
git checkout main
git merge develop
git push                         &  REM -> deploys PROD
```

The first time only, the repo owner must turn on Pages: **Settings → Pages → Source: "Deploy from a
branch" → `gh-pages` / `(root)` → Save**. The reason is explained in [RCA-pages-404.md](RCA-pages-404.md).

## Troubleshooting

| You see | Do this |
|---|---|
| `python` or `py` is not recognised (Windows) | Reinstall Python with "Add python.exe to PATH" ticked, then open a new PowerShell window |
| `running scripts is disabled on this system` | Use the exact command above, which includes `-ExecutionPolicy Bypass` |
| The site shows 404 | Pages is not switched on yet. See section 8 and [RCA-pages-404.md](RCA-pages-404.md) |
| `Address already in use` / port 8000 busy | Run `PORT=8010 bash scripts/run.sh`, or on Windows change `--port 8000` in `dry_run.ps1` |
| The app says "Engine could not start here" | Your network blocks `cdn.jsdelivr.net`. The app shows the precomputed result; everything else (CLI, API, tests) works offline |
| `cargo: command not found` | Rust is optional. Install it from rustup.rs if you want the cross-check |
| `'Microsoft.VisualStudio...' is not recognized` | A long install command was pasted in pieces, so cmd ran each piece as a command. Use `scripts\install_rust.cmd` instead; it needs no Visual Studio |
| `'cargo' is not recognized` right after installing | Open a new cmd window (PATH only updates in new windows) |
| `ModuleNotFoundError: wb_calc` | Activate `.venv` first, or rerun setup |
