# Putting the tracker online (Streamlit Community Cloud)

Streamlit Community Cloud runs this app for free straight from the public GitHub repo.
GitHub Pages can't: it only serves static files, and this app needs a Python server.

## One-time setup (about 10 minutes)

1. Open <https://share.streamlit.io> and click **Continue with GitHub**. Sign in as the
   GitHub account that owns `tongdav3/fantasy-league-tracker`, and approve the permissions
   Streamlit asks for. If it asks you to fill in a short profile, do that.
2. In the top-right corner click **Create app**, then choose
   **"Deploy a public app from GitHub"** (the "Yup, I have an app" option).
3. Fill in the form:
   - **Repository:** `tongdav3/fantasy-league-tracker`
   - **Branch:** `main`
   - **Main file path:** `app.py`
   - **App URL:** optional. Pick a short name, e.g. `yards-of-fun`, which gives
     `https://yards-of-fun.streamlit.app`.
4. Click **Advanced settings** (below the form):
   - **Python version:** choose **3.13**. If 3.13 isn't listed, choose 3.12. Don't use
     anything below 3.11, because the pinned packages need it.
   - **Secrets:** paste the block below exactly as it is (it's also in
     `.streamlit/secrets.example.toml`). Click **Save**.

     ```toml
     public_mode = true
     refresh_hours = 6

     [[leagues]]
     platform = "sleeper"
     league = "davidt0ng"
     season = "2026"
     auto_pull = true

     [[leagues]]
     platform = "espn"
     league = "1109483735"
     season = "2026"
     auto_pull = false
     ```
5. Click **Deploy**. The first build installs the packages and takes about 3–5 minutes; a log
   scrolls on the right. When it finishes, the app opens. The very first page load then pulls
   your league from Sleeper, about 20 seconds with a "Pulling league data…" spinner.

## What the settings mean

| Setting | Effect |
|---|---|
| `public_mode = true` | Never uses ESPN login cookies, and hides the "ignore cache" option. Keep this on for a public site. |
| `refresh_hours = 6` | Leagues marked `auto_pull` are re-pulled at most every 6 hours, when someone visits. |
| `[[leagues]]` blocks | The only leagues the "Pull data" dropdown offers. `auto_pull = true` loads that league automatically. |
| `allow_any_league = true` | (optional) Lets visitors type any league id. Leave it out to keep the site limited to your leagues. |

To change them later: on share.streamlit.io, click the **⋮** next to the app, then
**Settings → Secrets**, edit, and **Save**. The app restarts with the new settings.

## Day to day

- **Nothing to run weekly.** The site re-pulls your league when it's more than 6 hours old,
  and only re-downloads weeks that aren't final yet.
- **Sleeping:** an unvisited app goes to sleep. The next visitor sees a
  "wake up" button. After it wakes, the first page load pulls the data again (about 20 s).
- **New code:** every push to `main` redeploys automatically.
- **Problems:** on share.streamlit.io, click **⋮ → Manage app** to see logs, or
  **⋮ → Reboot app** to restart.
- **Who can see it:** apps deployed from a public repo are public by default. Use the app's
  **Share** button / **Settings → Sharing** if you want to limit viewers.

## Don'ts

- **Don't put ESPN cookies** (`espn_s2`, `SWID`) in the Secrets box. Anyone with the link could
  then see your private ESPN leagues. Public ESPN leagues need no cookies.
- **Don't commit `.streamlit/secrets.toml`.** It's gitignored. Use the Secrets box instead.
