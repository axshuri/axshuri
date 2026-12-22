# Quick Start — How to use this profile

This folder is a ready GitHub profile for **ARshi (@axshuri)**.
It works in two ways:

1. On GitHub, `README.md` is your profile page.
2. A GitHub Action keeps the numbers and cards up to date.

For every option and setting, read [SETUP.md](SETUP.md).

---

## 1. Put the files on GitHub

You need the repository **`axshuri/axshuri`**. GitHub shows its `README.md` on your profile page.

1. Open `https://github.com/axshuri/axshuri` in a browser.
2. Click **Add file → Upload files**.
3. Open this zip on your computer. Select **all files and folders inside it** (not the zip itself).
   Hidden items `.github` and `.gitignore` must be included.
4. Drag them into the GitHub upload area. The old `README.md` is replaced.
5. Write a short message, for example `new profile design`, and click **Commit changes**.

If you prefer Git on your computer:

```bash
git clone https://github.com/axshuri/axshuri.git
cd axshuri
# copy the zip contents into this folder, then:
git add -A
git commit -m "new profile design"
git push
```

After the upload, open `https://github.com/axshuri` and check the result.

---

## 2. Turn on the automatic update

The workflow file is `.github/workflows/update-profile.yml`.

1. Open the repository on GitHub.
2. Click **Settings → Actions → General**.
3. Under **Workflow permissions**, select **Read and write permissions**.
4. Save.
5. Open the **Actions** tab and allow workflows if GitHub asks.
6. Click **Update profile** in the left list, then click **Run workflow → Run workflow**.
7. Open the new run and read the log. A good run ends with:
   - `Summary: repos=... commits=... stars=...`
   - `... file(s) updated` or `No file changes. Everything is already up to date.`

From now on, the workflow runs every day at 04:23 UTC, and also when you change `config.json` or the code in `src/`.

The workflow uses the automatic secret `GITHUB_TOKEN`. You do not need to create it.
A personal token is optional. To add one, go to **Settings → Secrets and variables → Actions → New repository secret** and name it `PROFILE_TOKEN`.

---

## 3. Change your profile text and links

Edit `config.json`. Do not edit the Python files for normal changes.

| You want to change | Edit this in `config.json` |
| --- | --- |
| Name, tagline, location | `display_name`, `full_name`, `tagline`, `tagline_ru`, `location` |
| Short bio | `bio.en`, `bio.ru` |
| About text, interests, focus | `about.en`, `about.ru` |
| Technologies | `technologies.groups` |
| Featured projects | `featured_projects` (name, link, stack, `description.en`, `description.ru`) |
| Other repositories | `additional_repositories` |
| Social links | `socials` — set `url` and `label` |
| Colors | `theme.palette` |
| Number of languages or commits shown | `statistics.top_languages`, `statistics.activity_items` |
| Update time (cron) | `update_frequency.cron` **and** the `cron:` line in `.github/workflows/update-profile.yml` |

### Add Telegram, VK or Yandex

Find the entry in `socials`, then fill the URL and the label:

```json
{ "platform": "Telegram", "url": "https://t.me/your_handle", "label": "@your_handle" }
```

An entry with an empty `url` is hidden. Add a new object to the list to add another platform.

### Add a project

Copy one block in `featured_projects` and change the values:

```json
{
  "name": "MyProject",
  "repo": "axshuri/MyProject",
  "url": "https://github.com/axshuri/MyProject",
  "stack": ["TypeScript", "Next.js"],
  "description": {
    "en": "One or two real sentences about the project.",
    "ru": "Одно или два предложения о проекте."
  }
}
```

Describe only what the repository really does. Do not write claims that the code does not support.

### Apply a change

- **On GitHub:** commit the new `config.json`. The workflow starts by itself (if Actions is on).
- **On your computer (optional):**

  ```bash
  python -m src.main --verbose
  git add README.md README.ru.md assets config.json
  git commit -m "update profile"
  git push
  ```

  You need Python 3.11 or newer. No extra packages are needed.
  On a local computer, set a token first to avoid the small hourly limit:
  `export GITHUB_TOKEN=your_token` (macOS/Linux) or `set GITHUB_TOKEN=your_token` (Windows).
  Never commit the token.

---

## 4. What the files do

| File | Purpose |
| --- | --- |
| `README.md` | English profile. Generated. |
| `README.ru.md` | Russian profile. Generated. |
| `config.json` | Your text, links, projects, colors. Edit this. |
| `src/` | Python code that collects data and writes the files. |
| `assets/` | Generated SVG cards and data caches. |
| `.github/workflows/update-profile.yml` | The scheduled update job. |
| `SETUP.md` | Full guide with every option and fixes for common errors. |
| `QUICKSTART.md` | This file. |

Do not edit `README.md` or `README.ru.md` by hand. The next update will overwrite them. Change `config.json` or `src/` instead.

---

## 5. Common problems

| Problem | What to do |
| --- | --- |
| The profile still shows the old README | Wait a minute, then refresh. Check that `README.md` is in the repository root. |
| Images do not show | Check that the whole `assets` folder was uploaded. |
| The workflow did not start | Check that Actions is enabled, then run it by hand from the **Actions** tab. |
| The workflow fails at the push step | Set **Read and write permissions** in **Settings → Actions → General**. |
| The workflow says `No changes` | Nothing changed in the data. This is correct. |
| A number shows `—` | That data could not be read. Open the run log and search for `WARNING`. |
| Old arcade or trophy images | The old workflows `arcade.yml` and `trophy.yml` are still in the repository. Delete them if you do not want them. |

For more help, see [SETUP.md](SETUP.md).
