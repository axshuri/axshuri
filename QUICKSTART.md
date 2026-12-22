# Quick Start — Graphics-first GitHub profile

This folder is the GitHub profile for **ARshi (@axshuri)**.
`README.md` holds only SVG dashboard cards built from real GitHub data, plus an empty `About Me | Обо мне` heading at the bottom.
A GitHub Action regenerates every card automatically.

For every option, read [SETUP.md](SETUP.md).

---

## 1. Put the files on GitHub

You need the repository **`axshuri/axshuri`**. GitHub shows its `README.md` on your profile page.

1. Open `https://github.com/axshuri/axshuri` in a browser.
2. Click **Add file → Upload files**.
3. Unpack this zip. Select **all files and folders inside it**, not the zip itself.
   Include the hidden `.github` folder and `.gitignore`.
4. Drag them into the page. The old `README.md` is replaced.
   Delete the old `README.ru.md` if it is still in the repository. There is now one README for all three languages.
5. Write a short message, for example `graphics dashboard`, and click **Commit changes**.

With Git on your computer:

```bash
git clone https://github.com/axshuri/axshuri.git
cd axshuri
# copy the zip contents into this folder, then:
git add -A
git commit -m "graphics dashboard"
git push
```

Open `https://github.com/axshuri` to see the result. Switch GitHub between dark and light mode to check both card sets.

---

## 2. Turn on automatic updates

The workflow file is `.github/workflows/update-profile.yml`.

1. Open the repository and go to **Settings → Actions → General**.
2. Under **Workflow permissions**, choose **Read and write permissions** and save.
3. Open the **Actions** tab and allow workflows if GitHub asks.
4. Click **Update profile**, then **Run workflow**. Keep mode `full` for the first run.
5. Open the run log. A good run ends with `Summary: repos=... commits=...` and either `file(s) updated` or `No file changes`.

The workflow then runs on this schedule:

| Mode | When | What it does |
| --- | --- | --- |
| `light` | Every 30 minutes | Account, repositories, contributions, cached LOC and languages |
| `analytics` | Every 6 hours | Same, plus refresh LOC and languages for changed repositories |
| `full` | Daily at 04:23 UTC | Full historical recalculation: ignores LOC and language caches |

Each run uses `GITHUB_TOKEN`. No secret is needed. A personal token `PROFILE_TOKEN` is optional.

---

## 3. Change your profile

Edit `config.json`. Do not edit `README.md` or the Python files for normal changes.

| You want to change | Edit this in `config.json` |
| --- | --- |
| Name in the header | `display_name`, `full_name` |
| Brand labels | `brand`, `brand_fa` |
| Featured repository cards | `featured_projects` and `additional_repositories` (name, repo, url, stack) |
| Your About Me text | `about_me` |
| Chart colors | `theme.palette` |
| Shown languages and commits | `statistics.top_languages`, `statistics.activity_items` |
| Schedule | `update_frequency.light`, `.analytics`, `.full` |

### Write the About Me section

Put your text in `config.json`:

```json
"about_me": "Your text here."
```

The generator places it under `### About Me | Обо мне` at the very bottom of `README.md`.
If this value is empty, the heading stays with an empty area.
If you edit `README.md` by hand, the next run overwrites your text. Use `config.json`.

### Add a repository card

Copy one block in `featured_projects` or `additional_repositories`:

```json
{
  "name": "MyProject",
  "repo": "axshuri/MyProject",
  "url": "https://github.com/axshuri/MyProject",
  "stack": ["TypeScript", "Next.js"]
}
```

The card shows the live language, stars, and last push date from GitHub. The `stack` line is the only text from config.

### Schedule

GitHub Actions needs fixed cron lines. If you change the schedule, update both `config.json` and the three `cron:` lines in `.github/workflows/update-profile.yml`. The workflow compares the schedule string to pick the mode.

### Apply a change

- **On GitHub:** commit the new `config.json`. The workflow starts by itself.
- **On your computer (optional):**

  ```bash
  python -m src.main --mode analytics --verbose
  git add README.md assets config.json
  git commit -m "update profile"
  git push
  ```

  You need Python 3.11 or newer. No extra packages are needed.
  Set `GITHUB_TOKEN` in your environment first to avoid the small hourly limit on public requests. Never commit the token.

---

## 4. What the files do

| File | Purpose |
| --- | --- |
| `README.md` | The profile: SVG cards and the empty About Me heading. Generated. |
| `config.json` | Header text, repository cards, About Me text, settings. Edit this. |
| `src/` | Python code that collects data and writes the cards and README. |
| `assets/` | Generated SVG cards in dark and light variants, plus data caches. |
| `.github/workflows/update-profile.yml` | The scheduled update job. |
| `SETUP.md` | Full guide with every option and fixes for common errors. |
| `QUICKSTART.md` | This file. |

---

## 5. Common problems

| Problem | What to do |
| --- | --- |
| The profile still shows the old README | Wait a minute, then refresh. Check that `README.md` is in the repository root. |
| Images do not show | Check that the whole `assets` folder was uploaded. |
| The workflow did not start | Enable Actions, then run it by hand from the **Actions** tab. |
| The workflow fails at the push step | Set **Read and write permissions** in **Settings → Actions → General**. |
| The workflow says `No changes` | The data is the same. This is correct. |
| A value shows `—` | That data could not be read. Open the run log and search for `WARNING`. |
| Old Russian cards or `README.ru.md` remain | Delete `README.ru.md` and the old `assets/*_ru*.svg` files. They are no longer used. |

For more help, see [SETUP.md](SETUP.md).
