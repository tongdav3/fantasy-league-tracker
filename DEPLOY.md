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
   - **Secrets:** paste the block below, **change the password**, and click **Save**.
     (The same block is in `.streamlit/secrets.example.toml`.)

     ```toml
     public_mode = true
     refresh_hours = 6
     owner_password = "choose-a-long-password"

     [[leagues]]
     platform = "sleeper"
     league = "davidt0ng"
     season = "2026"

     [[leagues]]
     platform = "espn"
     league = "1109483735"
     season = "2026"
     ```
5. Click **Deploy**. The first build installs the packages and takes about 3–5 minutes; a log
   scrolls on the right. When it finishes, the app opens on an empty Home page.

## Privacy: who sees what

- **A visitor sees only the leagues opened in their own browser.** The Home page starts empty;
  nobody sees your league unless they open it themselves.
- **Remember on this device:** after you open a league, the page address carries it
  (`...?l=sleeper:1400...:2026`). Bookmark that address on your phone or laptop and it reopens
  your leagues. Nothing about you is stored on the server. Anyone you send that link to can
  open the same leagues.
- **Owner sign-in:** in the sidebar, **Owner sign-in** → enter your `owner_password`. Your
  `[[leagues]]` from the Secrets box then load automatically. **Sign out** removes them from
  that browser.
- League data is public on Sleeper and in public ESPN leagues. Anyone who knows your username
  or league id could look it up, here or on Sleeper itself. This site just doesn't advertise it.

## What the settings mean

| Setting | Effect |
|---|---|
| `owner_password` | Turns on **Owner sign-in**. Leave it out to have no sign-in at all. |
| `[[leagues]]` blocks | Your saved leagues. Shown and pulled only after you sign in. |
| `public_mode = true` | Never uses ESPN login cookies, and hides the "ignore cache" option. Keep this on. |
| `refresh_hours = 6` | An open league is re-pulled when its data is older than this. |

To change them later: on share.streamlit.io, click the **⋮** next to the app, then
**Settings → Secrets**, edit, and **Save**. The app restarts with the new settings.

## Dark mode

Top-right **⋮ → Settings → Theme**: Light, Dark, or "Use system setting" (follows your device).
Charts switch with it.

## Day to day

- **Nothing to run weekly.** Open your bookmark (or sign in). The site re-pulls a league when its
  data is more than 6 hours old, and only re-downloads weeks that aren't final yet.
- **Sleeping:** an unvisited app goes to sleep. The next visitor sees a "wake up" button.
  After it wakes, opening your bookmark pulls the data again (about 20 s for Sleeper).
- **New code:** every push to `main` redeploys automatically.
- **Reboot after some deploys.** The redeploy reruns `app.py` but can keep already-loaded
  modules (`ui/`, `metrics/`) from before the pull. The site then crashes on start with an
  `ImportError` for a name that does exist in the new code. Click **⋮ → Reboot app** after
  any push that:
  - changes several modules at once, or adds names that `app.py` imports;
  - changes `.streamlit/config.toml` (theme, fonts, static serving). The config is read only
    when the app starts, so without a reboot those changes never take effect.

  After rebooting, open the site once to check that Home loads.
- **Problems:** visitors never see error details. When part of a page fails they see "Something
  went wrong showing this part of the page…", and the rest of the page keeps working. The full
  error, with its traceback, is in the app logs: on share.streamlit.io, click **⋮ → Manage app**
  and search the log for `Failed showing` (the page and tab are named there). **⋮ → Reboot app**
  restarts the app.
- **Who can see it:** apps deployed from a public repo are public by default. Use the app's
  **Share** button / **Settings → Sharing** if you want to limit viewers.

## Don'ts

- **Don't put ESPN cookies** (`espn_s2`, `SWID`) in the Secrets box. Anyone with the link could
  then see your private ESPN leagues. Public ESPN leagues need no cookies.
- **Don't commit `.streamlit/secrets.toml`.** It's gitignored. Use the Secrets box instead.
