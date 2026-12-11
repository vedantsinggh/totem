<p align="center">
  <img src="src/totem/resources/icons/totem.svg" width="96" alt="TOTEM icon: Tot, a small totem spirit with an emerald sprout">
</p>

<h1 align="center">TOTEM</h1>

<p align="center">
  <b>A local-first personal workspace for Linux and Android.</b><br>
  Tasks, notes, focus, journal and an AI buddy in one calm app. Your data stays on your devices.
</p>

<p align="center">
  <img src="docs/screenshots/home-light.png" alt="TOTEM's Home: Tot's nudge, today's tasks, focus timer and scratchpad" width="860">
</p>

---

## Why TOTEM

Most productivity apps either want your data in their cloud or make you assemble a system from twenty
features. TOTEM aims to do neither:

- **Local-first.** Everything lives in one SQLite file on your laptop. There's no account, no server
  and no tracking.
- **Simple, opinionated core.** Capture → decide what's for today → focus → reflect. Every screen
  serves that loop.
- **A friendly face.** **Tot**, a hand-drawn totem spirit, reacts to your day, nudges you about what
  matters, and (if you allow it) chats with you like a friend.
- **Desktop and phone, no cloud.** The Android app syncs with the laptop directly over your Wi-Fi,
  through [Penger](https://github.com/vedantsinggh/penger).

| Notes | Ask Tot | Portrait / narrow windows |
| --- | --- | --- |
| <img src="docs/screenshots/notes-light.png" alt="Colorful note cards"> | <img src="docs/screenshots/asktot-light.png" alt="Chatting with Tot"> | <img src="docs/screenshots/portrait-home-light.png" alt="Home in a narrow window" width="200"> |

| Ink theme | Tasks | Make your avatar |
| --- | --- | --- |
| <img src="docs/screenshots/home-dark.png" alt="Home in the Ink (dark) theme"> | <img src="docs/screenshots/tasks-light.png" alt="Tasks with Today, Upcoming, All and Done views"> | <img src="docs/screenshots/avatar-builder.png" alt="The doodle avatar builder"> |

## Features

**Today (Home):** Tot's nudge in a speech bubble, status chips (overdue, due today, inbox, streak),
quick capture, today's tasks plus *Next up*, the focus timer, a scratchpad that saves as you type,
and recent notes.

**Tasks:** Today / Upcoming / All / Done views, priorities, projects and tags. Right-click (long-press
on the phone) to reschedule, change priority or start a focus session on a task.

**Quick-capture syntax:** type it all in one line:

```
Renew passport @fri !high #admin
```

`@today` `@tomorrow` `@mon…@sun` `@2026-12-24` · `!1`–`!4` or `!low` `!med` `!high` `!urgent` · `#tag`

**Notes:** a wall of colorful cards. Star the important ones; pick a color per topic. Clicking a card
opens a calm editor with autosave.

**Focus:** 15/25/50-minute sessions, optionally tied to a task. On the laptop the timer keeps running
across pages with a live countdown in the sidebar; on the phone it shows a countdown notification.
Every session counts toward your **streak**.

**Inbox and Journal:** capture now, sort later; one journal entry per day.

**Tot, your AI buddy (optional):** chat in **Ask Tot**, and with one explicit opt-in Tot checks in on
its own every few hours. Powered by Google Gemini with your own API key; see [Privacy](#privacy).

**Made to feel good:** Paper and Ink themes, a doodle avatar builder, bundled Bricolage Grotesque and
Caveat fonts, TOTEM's own title bar, and layouts that work from a 360 px portrait window to a wide
monitor.

## Install (desktop)

Requirements: Linux (developed on Kubuntu / KDE Plasma, Wayland and X11), Python 3.12 or newer.

```bash
sudo apt install python3-venv libxcb-cursor0   # libxcb-cursor0 only matters on X11
git clone https://github.com/vedantsinggh/totem.git
cd totem
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/totem
```

Optional: add TOTEM to your app launcher and put `totem` / `totem-sync` on your `PATH`:

```bash
scripts/install-desktop-entry.sh            # --uninstall removes it again
```

`.venv/bin/totem --home /tmp/demo` starts a separate, throwaway workspace.

## The Android app

Kotlin + Jetpack Compose, with the same design as the desktop: Tot, the Paper and Ink themes, note
cards, Today, Tasks, Focus, Inbox and Journal.

```bash
cd android
JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 ./gradlew assembleDebug testDebugUnitTest
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Use JDK 17 (a JDK that includes `javac`). The app needs Android 10 or newer.

## Sync between laptop and phone

TOTEM syncs **through Penger**, which already keeps a paired, encrypted connection between your phone
and laptop on your own network. There's no cloud and no account.

```
TOTEM (laptop) ─ totem-sync ◀─ Penger service ◀═ TLS, paired ═▶ Penger (phone) ◀─ TOTEM (phone)
```

1. Install and pair [Penger](https://github.com/vedantsinggh/penger) on both devices.
2. Put `totem-sync` on your `PATH` (`scripts/install-desktop-entry.sh` does it), then restart
   Penger's service: `systemctl --user restart penger`.
3. Install the TOTEM APK, built on the same machine as Penger's so both are signed with the same key.

The phone syncs when the app opens, a few seconds after every edit, and whenever the laptop changes
something. If you edit the same note on both sides, nothing is lost: you get a "(phone copy)" note
next to it. Penger's existing notes and to-do lists are copied into TOTEM once, the first time.
Details and merge rules: [docs/sync.md](docs/sync.md).

## Using TOTEM well

A two-minute rhythm that works:

- **Morning:** empty the inbox, keep Today to 3–5 tasks, start one 25-minute focus.
- **During the day:** capture without thinking (`Ctrl+N` / the gold **+**), tick things off.
- **Evening:** one journal line, and tomorrow's first task with `@tomorrow`.

| Shortcut | Action |
| --- | --- |
| `Ctrl+K` | Command palette: find or run anything |
| `Ctrl+P` | Quick switcher |
| `Ctrl+N` / `Ctrl+Shift+N` | New note / new task (`Ctrl+Tab` switches the type) |
| `Ctrl+Shift+I` | Capture to the inbox |
| `Ctrl+J` | Today's journal entry |
| `Ctrl+1`…`Ctrl+7` | Home, Inbox, Tasks, Notes, Projects, Journal, Ask Tot |
| `Ctrl+Shift+F` | Start / pause focus |
| `Ctrl+\` | Collapse the sidebar |
| `Ctrl+Shift+L` | Switch between the Paper and Ink themes |
| `Ctrl+,` | Settings |

## Privacy

| What | Where |
| --- | --- |
| Your workspace | `~/.local/share/totem/totem.db` (SQLite) |
| Settings | `~/.config/totem/settings.json` |
| Gemini API key | Your system keyring (KWallet / Secret Service), never in TOTEM's files |
| Phone ↔ laptop | Directly over your Wi-Fi via Penger, TLS with a pinned certificate |

- No telemetry, no account, and TOTEM works fully offline.
- **Tot only reaches Gemini if you add a key.** Chatting sends just your messages.
- **Proactive check-ins are a separate, explicit opt-in** ("Let Tot use Gemini with my workspace", off
  by default). Tot then sends a short summary: task titles and dates, note titles with a short
  preview, counts, your streak and your first name. It never sends whole notes, the journal or the
  scratchpad. **Settings → Preview** shows the exact text.

## How it's built

| Part | Stack |
| --- | --- |
| Desktop | Python 3.12+, PySide6 (Qt Widgets), SQLite via SQLAlchemy 2, pydantic, HTTPX, keyring |
| Android | Kotlin, Jetpack Compose (Material 3), SQLite |
| Sync | `totem-sync` CLI (no Qt) ⇄ Penger daemon module ⇄ Penger Android bridge service |
| AI | Gemini REST API, called off the UI thread; model chosen from what your key can use |

```
src/totem/
  app/            bootstrap, module registry, navigation, commands
  core/           models, repositories, services, events (no Qt: testable headless)
  sync/           sync engine, totem-sync CLI, Penger notes import
  integrations/   Gemini client and Tot's buddy logic
  ui/             theme tokens, doodles (Tot, avatars), components, window chrome
  modules/        one folder per page: home, inbox, tasks, notes, projects, journal, assistant, settings
android/          the Android app (app.totem)
tests/            pytest suite (desktop, sync, buddy, headless UI)
docs/             sync design and screenshots
```

A few design choices:

- **One `items` table for every kind of content.** Search, pinning, nesting and sync work everywhere
  without code in each module. Kind-specific fields that need indexes (task dates, project status)
  live in small detail tables.
- **UUID ids and soft deletes**, so data can sync between devices without collisions or lost deletes.
- **Services return immutable DTOs, never ORM objects**, and publish events that refresh the UI.
- **Design tokens drive everything.** One palette generates the Qt stylesheet; icons and doodles are
  SVG, recolored per theme. The phone app uses the same values.

## Development

```bash
.venv/bin/pytest                                   # desktop, sync and buddy tests (UI runs offscreen)
.venv/bin/python scripts/screenshot.py shots/      # render every page with sample data
python3 scripts/android_icons.py                   # regenerate the Android icons from Tot's SVG
```

## Roadmap

- A full Markdown editor with backlinks and `[[links]]`
- Task details, subtasks, and project pages with linked notes
- Tot on the phone, and smarter weekly reviews
- Penger's `@desk` / `@out` reminders driven by TOTEM tasks
- Full-text search (SQLite FTS5), plus backup, restore and export

## Credits

Icons are adapted from [Lucide](https://lucide.dev) (ISC). The fonts are
[Bricolage Grotesque](https://github.com/ateliertriay/bricolage) and
[Caveat](https://github.com/googlefonts/caveat) (SIL Open Font License; the licenses ship in
`src/totem/resources/fonts/`). Tot, the app icon and the avatar parts are original.
