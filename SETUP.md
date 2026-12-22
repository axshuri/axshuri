# SETUP — Graphics-first GitHub profile

A compact, mostly graphic GitHub profile dashboard for **ARshi (@axshuri)**.
The README contains SVG cards built from real GitHub data, one short row of repository links, and an empty `### About Me | Обо мне` heading at the bottom.

- **One README** for three languages: English, Russian, Persian.
- **GitHub native colors**: GitHub Dark tokens in dark cards, GitHub Light tokens in light cards. The contribution heatmap uses GitHub's green levels.
- **Static SVG only**: no scripts, no animations, no external fonts, no dependencies. GitHub renders each card as an image.
- **Automated**: GitHub Actions updates the data, cards, and README on a schedule and commits only when content changes.

---

## 1. Repository layout

| Path | Purpose |
| --- | --- |
| `README.md` | Generated profile: header, seven dashboard cards, repository links, About Me heading. |
| `config.json` | All settings and the only text you edit. |
| `src/main.py` | Entry point, modes, change detection, sync state. |
| `src/github_api.py` | HTTP client: retries, rate limits, pagination, GraphQL, downloads. |
| `src/statistics.py` | Data collection: profile, repositories, commits, contributions, LOC, languages. |
| `src/language_analysis.py` | Byte share per language. |
| `src/svg_generator.py` | Builds all SVG cards in dark and light variants. |
| `src/readme_builder.py` | Builds `README.md`. |
| `src/util.py` | JSON and text helpers that write only changed files. |
| `assets/header.svg`, `assets/header_light.svg` | Minimal header. |
| `assets/{dark,light}_stats.svg` | Statistics tiles. |
| `assets/{dark,light}_contributions.svg` | Contribution heatmap. |
| `assets/{dark,light}_languages.svg` | Language distribution. |
| `assets/{dark,light}_activity.svg` | Contribution bars by month and latest commits. |
| `assets/{dark,light}_repositories.svg` | Repository totals and repositories by language. |
| `assets/{dark,light}_featured.svg` | Featured repository cards. |
| `assets/{dark,light}_metrics.svg` | Coding metrics. |
| `assets/data/stats.json` | Central statistics file. Every card reads this data. |
| `assets/data/loc_cache.json` | Lines-of-code cache per repository. |
| `assets/data/api_cache.json` | Language cache per repository. |
| `assets/data/sync.json` | Last sync state. Local only, ignored by Git. |
| `.github/workflows/update-profile.yml` | Scheduled update job. |
| `requirements.txt` | Empty by design: Python standard library only. |

---

## 2. Data pipeline

```
GitHub API → collect_statistics() → stats dict → generate_assets() + build_readme() → changed files → workflow commit
```

All cards use the same `stats` dictionary. No card calls the API on its own.

| Data | Source | Notes |
| --- | --- | --- |
| Profile | `GET /users/{login}` | Followers, public repository count, join year. |
| Repositories | `GET /users/{login}/repos` | Owned, non-fork, excludes `exclude_repos`. Paginated. |
| Total commits | `GET /search/commits?q=author:{login}` | Falls back to per-repository commit counting if search fails. |
| Contributions | GraphQL `contributionsCollection` when a token is set; public contributions HTML page otherwise | Daily counts and levels for 12 months. |
| Languages | `GET /repos/{owner}/{repo}/languages` | Cached per `pushed_at`; byte share per language. |
| Lines of code | `codeload` tar.gz archives | Non-empty lines in source files; cached per `pushed_at`. |
| Latest commits | Public Atom feeds | Filtered by author; does not use the REST quota. |
| Repository totals | Computed from repositories | Stars, forks, updated in the last `activity_window_days`, counts by language. |

Accuracy rules:

- A missing number shows `—`. It is never replaced with zero or a guess.
- Partial data is logged as a warning and keeps cached values when available.
- All assets are built in memory first. If collection or rendering fails, the previous assets stay untouched and the workflow does not commit.
- `assets/data/sync.json` records `last_attempt`, `last_success`, mode, status, and updated files. It is ignored by Git so the timestamp does not create empty commits.

---

## 3. Update modes and schedule

| Mode | CLI | Schedule | Behavior |
| --- | --- | --- | --- |
| `light` | `--mode light` | Every 30 minutes (`*/30 * * * *`) | Fresh profile, repositories, commits, contributions. LOC is read from the local cache. Languages use the cache for unchanged repositories. |
| `analytics` | `--mode analytics` | Every 6 hours (`17 */6 * * *`) | Same, plus refreshes LOC and languages for repositories whose `pushed_at` changed. |
| `full` | `--mode full` | Daily at 04:23 UTC (`23 4 * * *`) | Ignores LOC and language caches and recalculates everything. |

- `workflow_dispatch` runs `full` by default; you can pick another mode.
- `--skip-loc` is kept as an alias for `--mode light`.
- GitHub Actions needs fixed cron lines. Keep `config.json → update_frequency` and the three `cron:` lines in `.github/workflows/update-profile.yml` in sync. The workflow uses the schedule string to pick the mode.
- `concurrency: group: update-profile` with `cancel-in-progress: false` prevents overlapping runs.
- The job commits only `README.md` and `assets/`. Nothing is committed when no content changed.
- `push` triggers run the default `analytics` mode when `config.json`, `src/**`, or the workflow file changes.

---

## 4. Workflow setup

1. Repository **Settings → Actions → General → Workflow permissions**: choose **Read and write permissions**.
2. The workflow uses `permissions: contents: write` and `GITHUB_TOKEN: ${{ secrets.PROFILE_TOKEN || secrets.GITHUB_TOKEN }}`.
3. `GITHUB_TOKEN` is enough for public data. With a token, the contribution calendar comes from GraphQL.
4. Optional: add a personal access token as the secret `PROFILE_TOKEN` in **Settings → Secrets and variables → Actions**. Never store a token in a file.

Rate limits: unauthenticated REST is 60 requests per hour. A cached run makes about 2 REST calls, 1 search call, and a few non-API requests. GraphQL and authenticated REST have much higher limits.

---

## 5. Configuration reference (`config.json`)

| Key | Meaning |
| --- | --- |
| `username` | GitHub login. |
| `display_name` | Large name in the header. |
| `full_name` | Small line under the name. |
| `brand`, `brand_fa` | Brand label in Latin and Persian in the header. |
| `profile_url` | Target of the header link. |
| `about_me` | Text placed under `### About Me \| Обо мне` at the bottom. Empty by default. |
| `featured_projects` | List of repository cards: `name`, `repo`, `url`, `stack`. |
| `additional_repositories` | More repository cards, same fields. |
| `theme.palette.dark`, `.light` | Optional color overrides. Any valid key replaces the default token color. |
| `statistics.exclude_repos` | Repository names to exclude from statistics. |
| `statistics.top_languages` | Number of language bars. |
| `statistics.activity_items` | Number of latest commits shown. |
| `statistics.activity_window_days` | Window for "updated" repository counts. |
| `statistics.loc.*` | Limits for archive size, extracted size, and file size when counting lines. |
| `update_frequency.light`, `.analytics`, `.full` | Cron expressions kept in sync with the workflow. |

The header, titles, tile labels, and footers are built into `src/svg_generator.py` in English, Russian, and Persian. Edit the `TRI` dictionary there to change a label.

---

## 6. Visual system

Dark palette (GitHub Dark tokens):

| Token | Color |
| --- | --- |
| Background | `#0D1117` |
| Panel | `#161B22` |
| Secondary surface | `#21262D` |
| Border | `#30363D` |
| Text / secondary / muted | `#E6EDF3` / `#9198A1` / `#6E7681` |
| Accent, green, yellow, red, purple | `#2F81F7`, `#3FB950`, `#D29922`, `#F85149`, `#A371F7` |
| Heatmap levels 0–4 | `#161B22`, `#0E4429`, `#006D32`, `#26A641`, `#39D353` |

Light palette uses GitHub Light tokens: background `#FFFFFF`, panel `#F6F8FA`, border `#D0D7DE`, text `#1F2328`, secondary `#656D76`, accent `#0969DA`, green `#1A7F37`, yellow `#9A6700`, red `#CF222E`, purple `#8250DF`, heatmap levels `#EBEDF0`, `#9BE9A8`, `#40C463`, `#30A14E`, `#216E39`.

README uses `<picture>` with `prefers-color-scheme` sources and separate dark and light files. This is reliable on GitHub, where SVG images do not run your CSS media queries. No gradients, neon colors, or glow effects are used.

---

## 7. Multilingual text

- Each card has a short title in English, Russian, and Persian, and trilingual labels on tiles and footers.
- Persian text is a separate SVG text element with `direction="rtl"`, placed on the right. Dates and numbers stay in left-to-right order and are never mirrored.
- The font stack is monospace first, then Persian-capable fonts (`Vazirmatn`, `Tahoma`, `Noto Sans Arabic`, `DejaVu Sans`) for glyph fallback. No font is downloaded or embedded.
- Repository names, language names, and stack names stay in their original form.

---

## 8. Run locally

Requirements: Python 3.11 or newer. No packages to install.

```bash
python -m src.main --mode analytics --verbose
```

Optional environment variable: `GITHUB_TOKEN` (or `GH_TOKEN`).

Output: the script prints written files, a one-line summary, and `Last successful sync`. A second run with the same data prints `No file changes. Everything is already up to date.`

---

## 9. Verification and troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `Config is missing the required key` | Add the named key to `config.json`. Required keys: `username`, `display_name`, `featured_projects`. |
| `Statistics collection failed` | Check the network, the username, and the token. Previous assets are kept. |
| A value shows `—` | The source was unavailable or rate limited. Check the log for `WARNING`. |
| Workflow push rejected | Set **Read and write permissions** under **Actions → General**. |
| Workflow did not start on a schedule | Scheduled workflows only run on the default branch and may be delayed at busy times. |
| Workflow failed and nothing changed | This is expected on failure. Fix the cause and rerun. |
| Old files `README.ru.md` or `assets/*_ru*.svg` | No longer generated. Delete them from the repository. |
| Persian text clipped or reversed | Keep Persian in `_rtl()` text elements. Do not add letter-spacing to Persian text. |

Checks before committing changes to the generator:

```bash
python -m compileall -q src
python -m src.main --mode light --verbose
python -m src.main --mode light --verbose   # second run: No file changes
```
