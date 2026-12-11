# TOTEM on your phone (synced through Penger)

TOTEM has an Android app. It syncs with TOTEM on your laptop **through Penger**, privately over your
own Wi-Fi: there is no account, no cloud, and no server in between.

```
TOTEM (laptop) ── SQLite ── totem-sync ◀── Penger service ◀═ TLS, paired ═▶ Penger (phone) ◀── TOTEM (phone)
                                              │                                   ▲
                                              └── "totem-changed" event ───────────┘ (phone pulls promptly)
```

## Set up

1. On the laptop, link TOTEM's commands so Penger can find them:
   `scripts/install-desktop-entry.sh` (also adds the launcher), or just
   `ln -s "$PWD/.venv/bin/totem-sync" ~/.local/bin/`.
2. Restart Penger's service so it loads TOTEM sync: `systemctl --user restart penger`.
3. On the phone, install **Penger** (paired with the laptop as usual) and **TOTEM**:
   `android/app/build/outputs/apk/debug/app-debug.apk`. Both must be signed with the same key (they
   are, when built on the same machine), because only apps signed like Penger may use its bridge.
4. Open TOTEM on the phone. It syncs when it opens, a few seconds after every edit, and whenever the
   laptop changes something while the phone is connected.

The first sync also brings in Penger's own notes and to-do lists, once: notes become TOTEM notes, and
each to-do list becomes a project with one task per line (done state and `@desk`/`#tags` kept).
`~/Notes/Penger` itself is only read, never changed. Run it by hand with `totem-sync import-penger`.

## What syncs

Notes (colors, stars, pins), tasks and projects (dates, priorities, done state), journal entries,
inbox captures, the scratchpad, focus sessions (so phone focus counts toward your streak), and your
name and avatar.

## How edits merge (nothing is silently lost)

- Every document carries the laptop version it was edited from (`base_updated_at`).
- Changed on one side only: that side wins.
- Changed on both: an edit beats a delete; for notes, journal and the scratchpad with different text,
  the laptop keeps its version and the phone's becomes a **"(phone copy)"** note; for everything else
  the newer edit wins.
- The laptop stamps every accepted change with its own clock and returns it, so the phone always
  knows the laptop's version. "What's new" uses only the laptop's clock, so clock differences between
  the devices never matter.
- Large syncs are paged (Android's binder carries ~1 MB per call).

## Pieces

| Where | File | Role |
| --- | --- | --- |
| Laptop, TOTEM | `src/totem/sync/engine.py` | merge rules, paging, cursor |
| Laptop, TOTEM | `src/totem/sync/cli.py` | `totem-sync exchange / status / import-penger` (no Qt) |
| Laptop, TOTEM | `src/totem/sync/penger_import.py` | one-time import of `~/Notes/Penger` |
| Laptop, Penger | `daemon/penger_totem.py` | `/v1/totem/sync` → `totem-sync exchange`; `totem-changed` events |
| Phone, Penger | `TotemBridge.kt` | signature-protected bound service; forwards to the laptop |
| Phone, TOTEM | `android/…/sync/` | `PengerBridge` (Messenger), `SyncManager`, `Merge` |

The desktop app notices syncs made while it is open (a stamp file `totem-sync` touches) and refreshes.

## Build the Android app

```bash
cd android
JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 ./gradlew assembleDebug testDebugUnitTest
```
