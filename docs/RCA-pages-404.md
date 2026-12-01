# RCA and fix: GitHub Pages returned 404 (1 Dec 2026)

## Symptom
https://mehtarachit.github.io/wealth-buddy-pilot/ showed "404: There isn't a GitHub Pages site here",
although the code was on `main` and CI was green.

## Root cause
GitHub Pages was **never switched on for the repository**. The original workflow (`pages.yml`)
used `actions/configure-pages` + `actions/deploy-pages`, and those only work after someone with
admin rights sets **Settings → Pages → Source = GitHub Actions**. That had not been done, so
every deploy run failed at its first Pages step:

```
##[error]Get Pages site failed. Please verify that the repository has Pages enabled and configured
to build using GitHub Actions ... Error: Not Found
```
(Run 46582263957 and run 46582670119, job "build", step `actions/configure-pages@v5`.)

The build tooling could not switch Pages on by itself. The Actions token cannot enable Pages, and
the Pages settings API is not available to the assistant's session. So nothing was published.

Contributing factor: the deploy depended on a manual setting that the README listed only as a
step to do after pushing. Nothing in CI flagged that the setting was missing.

## Fix (what changed)
1. **Branch-based publishing.** `deploy.yml` replaces `pages.yml`. It builds the app and commits it
   to a `gh-pages` branch, using `peaceiris/actions-gh-pages` with `contents: write`. That works with
   the standard *Deploy from a branch* Pages setting.
2. **Separate environments:**
   | Environment | Branch | URL | Footer label |
   |---|---|---|---|
   | Local | your machine | http://127.0.0.1:8000 | `Environment: LOCAL` |
   | Dev | `develop` | https://mehtarachit.github.io/wealth-buddy-pilot/dev/ | `Environment: DEV` |
   | Prod | `main` | https://mehtarachit.github.io/wealth-buddy-pilot/ | `Environment: PROD` |
3. **Tests gate every deploy.** The deploy job runs only after the engine tests, the API tests, the
   Rust build and the Python-vs-Rust cross-check have all passed.
4. The `gh-pages` branch was seeded with a prod build at the root and a dev build in `/dev/`.

## One-time setting (repo owner)
GitHub requires this click from an admin; no workflow can do it.
**Settings → Pages → Build and deployment → Source: "Deploy from a branch" → Branch: `gh-pages`, folder `/ (root)` → Save.**
The site appears about a minute later.

## Promotion flow from now on
```
feature work ──► develop  (CI + deploy to DEV /dev/)  ──► check DEV ──► merge develop into main ──► PROD
```

## How to verify
- The repo's **Actions** tab shows "Deploy (dev and prod) to GitHub Pages" in green for `develop` and for `main`.
- `/dev/` shows `Environment: DEV` in the footer, and the root shows `Environment: PROD`.
- The footer says "Engine ready: wb_calc running in your browser" once Pyodide loads.
