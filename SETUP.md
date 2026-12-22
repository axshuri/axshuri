# SETUP — Automated GitHub Profile for ARshi (`axshuri`)

This repository is a complete, automated GitHub profile README for **Arshi Sabzevari** (`axshuri`), built around the **Kasif Coding — کثیف کدزن** identity.

The stats, SVG cards and both README files are **generated** from public GitHub data and `config.json`. Nothing is hardcoded and nothing is faked: when a value cannot be measured, the cards show `—`.

The design is inspired by the architecture of [Andrew6rant/Andrew6rant](https://github.com/Andrew6rant/Andrew6rant) (a Python generator that updates SVG assets on a schedule), but the code, layout, and assets are an original implementation.

---

## 1. Project structure

```text
axshuri/
├── README.md                      # English profile (generated)
├── README.ru.md                   # Russian profile (generated)
├── SETUP.md                       # This guide
├── config.json                    # Single source of truth for content and design
├── requirements.txt               # Empty on purpose: standard library only
├── src/
│   ├── __init__.py
│   ├── github_api.py              # REST + GraphQL client (retries, pagination, rate limits)
│   ├── statistics.py              # Collection of profile, repos, commits, LOC, contributions, activity
│   ├── language_analysis.py       # Byte-based language aggregation
│   ├── svg_generator.py           # Monochrome SVG cards (dark/light, EN/RU)
│   ├── readme_builder.py          # Renders README.md and README.ru.md
│   ├── util.py                    # Write-only-if-changed helpers
│   └── main.py                    # Entry point
├── assets/
│   ├── header.svg                 # EN header, dark theme
│   ├── header_light.svg           # EN header, light theme
│   ├── header_ru.svg              # RU header, dark theme
│   ├── header_ru_light.svg        # RU header, light theme
│   ├── dark_stats.svg             # EN statistics card, dark
│   ├── light_stats.svg            # EN statistics card, light
│   ├── dark_languages.svg         # EN languages card, dark
│   ├── light_languages.svg        # EN languages card, light
│   ├── dark_activity.svg          # EN activity card, dark
│   ├── light_activity.svg         # EN activity card, light
│   ├── dark_stats_ru.svg          # RU statistics card, dark
│   ├── light_stats_ru.svg         # RU statistics card, light
│   ├── dark_languages_ru.svg      # RU languages card, dark
│   ├── light_languages_ru.svg     # RU languages card, light
│   ├── dark_activity_ru.svg       # RU activity card, dark
│   ├── light_activity_ru.svg      # RU activity card, light
│   └── data/
│       ├── stats.json             # Latest collected statistics (transparent, no secrets)
│       ├── api_cache.json         # Language API cache (keyed by repo push time)
│       └── loc_cache.json         # LOC cache (keyed by repo push time)
└── .github/
    └── workflows/
        └── update-profile.yml     # Scheduled + manual update workflow
```

---

## 2. Requirements

- **Python 3.11+** (only the standard library; see `requirements.txt`).
- A GitHub repository named exactly **`axshuri/axshuri`** so GitHub renders `README.md` as the profile.
- GitHub Actions enabled for the repository.

No pip packages are required. `pip install -r requirements.txt` is harmless and does nothing.

---

## 3. Quick start (local)

From the repository root:

```bash
python -m src.main --verbose
```

Useful options:

| Option | Effect |
| --- | --- |
| `--verbose` | Debug logs, including per-repository LOC lines |
| `--skip-loc` | Skip archive downloads and line counting (fast run) |
| `--config PATH` | Use another config file |

Without a token the script works, but the GitHub REST limit is **60 requests per hour**. Requests are cached (languages, LOC) so later runs use only a few calls. To raise the limit locally:

```bash
export GITHUB_TOKEN=ghp_...   # never commit this value
python -m src.main --verbose
```

What a run does:

1. Reads `config.json`.
2. Collects statistics (REST + GraphQL when a token is set, otherwise public fallbacks).
3. Regenerates the 16 SVG cards and `assets/data/stats.json`.
4. Regenerates `README.md` and `README.ru.md`.
5. Writes **only files whose content changed**. A second run with the same data prints `No file changes`.

Both invocations work: `python -m src.main` and `python src/main.py`.

---

## 4. Deploying to GitHub

1. Open the repository **`axshuri/axshuri`** (it already exists and is the profile repository).
2. Replace the old `README.md` with the generated one, and add all other files from this project:
   - `README.md`, `README.ru.md`, `SETUP.md`, `config.json`, `requirements.txt`
   - `src/`, `assets/`, `.github/workflows/update-profile.yml`
3. Commit and push to `main`.

Notes on the migration from the old profile:

- The old README (`Hey 👋What's Up?` with colourful devicons and shields badges) is fully replaced by the monochrome design. The **Kasif Coding — کثیف کدزن** identity, the account name `ARshi`, and the `@axshuri` handle are preserved.
- The old workflows `arcade.yml` (bomberman contribution graph) and `trophy.yml` (trophy card) are **left untouched** in the repository. The new README does not use their images. Delete those two workflow files if you do not want the old assets updated in `pacman-output` / `trophy-output` branches.
- The repository `axshuri/contributions` from the project brief is **not public** (GitHub returns 404), so it is not listed in the README and its features were not described. If you make it public later, add it to `additional_repositories` in `config.json`.
- The project descriptions were verified against each repository's actual README and source code on 2026-12-22. Nothing was invented.

4. In **Settings → Actions → General → Workflow permissions**, make sure *Read and write permissions* is allowed (the workflow also declares `permissions: contents: write`).
5. Run the workflow once by hand: **Actions → Update profile → Run workflow**. Check the logs.

---

## 5. Configuration (`config.json`)

Everything a user normally edits lives in `config.json`. You never need to touch Python code to change identity, bio, technologies, social links, projects, or colors. After editing, run the generator locally or push the change (the workflow runs on `config.json` changes).

### Identity

| Key | Meaning | Current value |
| --- | --- | --- |
| `username` | GitHub login, also the account identifier | `axshuri` |
| `display_name` | Primary display name | `ARshi` |
| `full_name` | Full name shown in the header | `Arshia Sabzevari` |
| `brand` / `brand_fa` | Brand and Persian tagline | `Kasif Coding` / `کثیف کدزن` |
| `tagline` | Plain-text tagline (docs, metadata) | `Kasif Coding — کثیف کدزن` |
| `tagline_ru` | Russian tagline for the header | `Пишу код. Создаю проекты. Изучаю технологии.` |
| `tagline_alt_ru` | Alternative Russian tagline (kept for future use) | `Код — это инструмент. Создание — это цель.` |
| `location` | Location metadata | `Iran` |
| `profile_url` | Target of the header link | `https://github.com/axshuri` |

### Bio and About

- `bio.en` / `bio.ru` — short introduction shown under the header (RU: at the top of «Обо мне»).
- `about.en` / `about.ru`:
  - `text` — the About paragraph.
  - `interests` — list of `{title, text}` items.
  - `focus_title` — heading above the focus list.
  - `focus` — list of `{title, text}` items.

Keep claims modest. Do not add experience or skills that the repositories do not show.

### Technologies

```json
"technologies": {
  "note": { "en": "...", "ru": "..." },
  "groups": [
    { "en": "Languages", "ru": "Языки", "items": ["TypeScript", "C#", "..."] }
  ]
}
```

Items are rendered as inline code spans separated by `·`. Current entries come from the public repositories (languages, dependencies, tooling); edit freely.

### Featured projects and other repositories

```json
"featured_projects": [
  {
    "name": "Pord",
    "repo": "axshuri/Pord",
    "url": "https://github.com/axshuri/Pord",
    "stack": ["TypeScript", "Next.js", "React", "IndexedDB"],
    "description": { "en": "...", "ru": "..." }
  }
]
```

`additional_repositories` uses the same idea plus a fallback `language`. In the table, the **Main language** column uses the live language reported by GitHub when the repository is public; the `language` value is only a fallback.

### Social links

```json
"socials": [
  { "platform": "GitHub",    "url": "https://github.com/axshuri", "label": "github.com/axshuri" },
  { "platform": "Website",   "url": "https://axshuri.ir",         "label": "axshuri.ir" },
  { "platform": "Telegram",  "url": "", "label": "" },
  { "platform": "VK",        "url": "", "label": "" },
  { "platform": "Yandex",    "url": "", "label": "" }
]
```

Only entries with a non-empty `url` are rendered. `Telegram`, `VK`, and `Yandex` are pre-created with empty URLs because no confirmed handles were available; fill `url` and `label` (and add more entries if needed) and they appear automatically. No handle is ever invented.

### Theme

```json
"theme": {
  "primary": "dark",
  "palette": { "dark": {}, "light": {} }
}
```

`palette` accepts overrides for any key in the built-in palettes: `background`, `panel`, `border`, `grid`, `text`, `muted`, `faint`, `level0` … `level4`. Example:

```json
"palette": { "dark": { "text": "#f5f5f0", "border": "#303030" }, "light": {} }
```

The visual system is monochrome on purpose (black, charcoal, white, muted gray). Avoid adding saturated colors.

### Statistics settings

| Key | Meaning | Default |
| --- | --- | --- |
| `exclude_repos` | Repositories excluded from the calculations (by name or `owner/name`) | `["axshuri"]` (the profile repo itself) |
| `top_languages` | Number of language rows in the languages card; the rest is grouped as `Other` | `8` |
| `activity_items` | Number of latest commits shown in the activity card | `6` |
| `activity_window_days` | Window for “repositories updated recently” | `30` |
| `loc.max_file_bytes` | Ignore source files larger than this | `2000000` |
| `loc.max_archive_bytes` | Skip archives larger than this | `62914560` |
| `loc.max_extracted_bytes` | Stop counting inside one archive after this many bytes | `157286400` |

### Update frequency

```json
"update_frequency": { "cron": "23 4 * * *", "note": "..." }
```

GitHub Actions schedules are defined in the workflow file, not in JSON. When you change the schedule, update **both**:

1. `config.json` → `update_frequency.cron` (documentation).
2. `.github/workflows/update-profile.yml` → `on.schedule[0].cron`.

The current cron runs daily at 04:23 UTC. GitHub may delay scheduled runs at busy times.

---

## 6. How the statistics are collected

| Metric | Source | Notes |
| --- | --- | --- |
| Public repositories | REST `GET /users/{login}` → `public_repos` | 19 at the time of writing |
| Total commits | REST `GET /search/commits?q=author:{login}` → `total_count` | Counts public commits linked to the account. Fallback: one `GET /repos/{owner}/{repo}/commits?author={login}&per_page=1` per repo, count from the `Link` header |
| Stars received | REST `GET /users/{login}/repos` | Sum of `stargazers_count` over owned, non-fork repositories |
| Followers | REST `GET /users/{login}` | |
| Contributions (last year) | GraphQL `contributionsCollection.contributionCalendar` | With a token. Without a token, the public page `github.com/users/{login}/contributions` is parsed instead (total, per-day levels, counts) |
| Lines of code | codeload tar.gz archives + `assets/data/loc_cache.json` | Non-empty lines in recognized source files, excluding `node_modules`, `vendor`, `dist`, `build`, `.next`, hidden folders/files, minified files, lock files, binaries. Cached per repository by `pushed_at`, so unchanged repositories are not downloaded again |
| Languages | REST `GET /repos/{owner}/{repo}/languages` | Byte counts aggregated across repositories; cached per repository by `pushed_at` in `assets/data/api_cache.json` |
| Repository activity | Repository `pushed_at` + REST search/latest commits | “N repositories updated in 30 days”, latest data date, and latest public commits |
| Latest commits | Public Atom feeds `github.com/{owner}/{repo}/commits/{branch}.atom` | Filtered to entries authored by `{login}`; does not use the REST quota and works without a token |
| Streaks, active days, best day | Contribution calendar | Computed from the per-day data |

Data flow:

```text
GitHub REST + GraphQL + public pages
                │
                ▼
     src/statistics.py  ──►  assets/data/*.json (caches, stats)
                │
                ▼
     src/svg_generator.py ──► assets/*.svg (16 cards)
     src/readme_builder.py ──► README.md, README.ru.md
```

### Handling of API problems

- **Pagination:** list endpoints follow the `Link: rel="next"` header (up to 20 pages).
- **Rate limits:** short waits (≤ 60 s) are retried; longer waits raise `RateLimitError` with the reset time. Language collection stops calling the API and reuses cached values for the remaining repositories. Commit search falls back to per-repository counting. The run continues with partial data and logs a warning; unmeasured values become `—`.
- **Transient 5xx / network errors:** retried with exponential backoff (up to 3 attempts).
- **Authentication errors:** HTTP 401 produces a clear message and exit code 1.
- **Missing data:** a missing repository, empty archive, missing Atom feed, or failed contribution calendar never produces a fake number. Contributing metrics are `None` and render as `—`.
- **Exit codes:** `0` on success (including “no changes”), `1` when collection or rendering fails. The workflow shows the failure in the Actions log.

---

## 7. Automated updates (GitHub Actions)

Workflow: `.github/workflows/update-profile.yml`

| Trigger | When |
| --- | --- |
| `schedule` | Daily at 04:23 UTC (`cron: "23 4 * * *"`); change it here and in `config.json` |
| `workflow_dispatch` | Manually from the Actions tab |
| `push` | On `main`, only when `config.json`, `src/**`, or the workflow file change |

Steps:

1. Checkout, Python 3.11, `pip install -r requirements.txt` (no-op).
2. `python -m src.main --verbose` with `GITHUB_TOKEN` from secrets.
3. If `git status --porcelain` is empty, it prints `No changes: …` and stops. No empty commit is made.
4. Otherwise it commits `README.md`, `README.ru.md`, and `assets` with the message `chore: update profile statistics` and pushes.

### Secrets

| Secret | Required | Purpose |
| --- | --- | --- |
| `GITHUB_TOKEN` | Automatic | Provided by GitHub Actions; enough for all public data. Used as a fallback. |
| `PROFILE_TOKEN` | Optional | Personal access token. If it exists, it is used instead of `GITHUB_TOKEN` (higher limits, works if you later read private data). Add it under **Settings → Secrets and variables → Actions → New repository secret**. |

The workflow expression is `${{ secrets.PROFILE_TOKEN || secrets.GITHUB_TOKEN }}`.

Security rules:

- The token is read from an environment variable only. It is never written to a file, README, SVG, log, or cache.
- Never put a token in `config.json` or commit a `.env` file (`.gitignore` excludes `.env`).
- Use the smallest permission scope possible if you create `PROFILE_TOKEN` (a classic token with `public_repo` is enough for public data; `repo` is only needed for private data).

---

## 8. Themes, Russian version, and UTF-8

- Every card is generated twice: dark and light. The README uses GitHub's native theme detection:

  ```html
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/dark_stats.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/light_stats.svg">
    <img src="assets/light_stats.svg" width="100%" alt="...">
  </picture>
  ```

  GitHub resolves the relative `assets/...` paths inside the repository, so no external image host is used and no link can break.

- **Two separate README files** are generated because GitHub renders `README.md` at the repository root and `README.ru.md` at `blob/main/README.ru.md`. Both start with a switcher:
  - `README.md`: `**English** | [Русский](README.ru.md)`
  - `README.ru.md`: `[English](README.md) | **Русский**`
- Both languages use the **same** statistics run and the **same** workflow; the Russian cards are `*_ru.svg` files generated from the same data.
- All files are UTF-8 with LF line endings. Cyrillic renders with the system monospace font stack (`JetBrains Mono`, `IBM Plex Mono`, `DejaVu Sans Mono`, `Liberation Mono`, `Consolas`, `Menlo`). No external web fonts are loaded, so GitHub's image proxy cannot block them.
- The Arabic-script brand `کثیف کدزن` is placed in Markdown with `<span dir="rtl" lang="fa">` so GitHub applies correct bidi rendering. It is intentionally not drawn inside SVG, where bidi shaping depends on the viewer.
- To add another language you would add a locale to `TEXT` in `svg_generator.py`, a builder in `readme_builder.py`, and a matching entry in `generate_assets`. The current two languages are English and Russian.

### SVG validity

`generate_assets()` parses every generated SVG with `xml.etree.ElementTree` before returning it. Invalid XML aborts the run. SVGs contain no scripts, no animations, no external references, and include `<title>` and `<desc>` for accessibility.

---

## 9. Verification and troubleshooting

Checks that do not call the API:

```bash
python -m compileall -q src                  # syntax check
python -c "import xml.etree.ElementTree as ET, glob; [ET.parse(p) for p in glob.glob('assets/*.svg')]; print('svg ok')"
```

Checks that call GitHub:

```bash
python -m src.main --verbose
python -m src.main --verbose   # second run should print: No file changes
```

| Symptom | Cause and fix |
| --- | --- |
| `No GITHUB_TOKEN set` warning | Normal locally. Set `GITHUB_TOKEN` for 5,000 requests/hour. |
| `GitHub API rate limit reached` | Wait for the reset time shown in the log, or set a token. Cached language/LOC data is still reused. |
| `GitHub rejected the token (HTTP 401)` | The token is invalid or expired. Replace `PROFILE_TOKEN` (or the local environment variable). |
| Contributions show `—` | GraphQL failed and the public contributions page could not be parsed. Check the log line `Contribution calendar unavailable`. The summary card then wastes no space on fake numbers. |
| LOC seems too low or `—` | An archive was over the size cap or could not be downloaded. Raise `statistics.loc.max_archive_bytes` or check the `WARNING` lines. The total is partial only when some repositories are missing; delete `assets/data/loc_cache.json` to force a full recount. |
| Languages look dated after a push | The language cache is keyed by repository `pushed_at`. A run after a push refreshes it. Delete `assets/data/api_cache.json` to force a full refresh. |
| Workflow runs but makes no commit | There were no changes. This is the intended “no unnecessary commits” behavior. |
| Workflow fails to push | Check **Settings → Actions → General → Workflow permissions** allows write access, and that branch protection does not block `github-actions[bot]`. |
| README images do not show in light/dark mode | Make sure `assets/` was committed together with the README and that the file names match the `srcset` values in the README. |
| A `.github/workflows` schedule does not fire | Scheduled workflows only run on the default branch and can be delayed. Use `workflow_dispatch` to test. |

---

## 10. Design notes

- Palette: black `#0b0b0b`, charcoal panels `#101010`, borders `#262626`, off-white text `#f1f1ee`, muted gray `#8d8d87`; light theme uses `#f3f3f0` / `#fbfbf9` / `#121212`. No gradients, no saturated colors, no emojis, no decorative badges.
- Typography: monospace stack with wide letter-spacing on small uppercase labels, heavy 800-weight numerals, a large stencil-offset name, and one deterministic barcode strip derived from the username.
- Structure: numbered editorial sections (`01 — About` … `07 — Contact`) in English, `01 — Обо мне` … `07 — Контакты` in Russian.
- Motion: none. The SVGs are static.

To change wording, colors, projects, or links, edit `config.json` and run `python -m src.main`. To change the layout or section headings, edit `src/svg_generator.py` (cards) or `src/readme_builder.py` (Markdown).
