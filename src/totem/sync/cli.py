"""``totem-sync``: the headless door into TOTEM's data, used by the Penger daemon.

    totem-sync exchange        JSON request on stdin -> JSON response on stdout
    totem-sync status          {"ok": true, "items": n, "version": 1, "db": path}
    totem-sync import-penger   copy ~/Notes/Penger notes and to-dos into TOTEM (idempotent)

Never imports Qt, so it starts fast and runs while the desktop app is closed.
SQLite WAL lets it write safely while the app is open; the app notices
external writes and refreshes by itself.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from totem.core.context import AppContext
from totem.settings.paths import AppPaths
from totem.sync.docs import SYNC_VERSION
from totem.sync.engine import SyncEngine, SyncError

MAX_STDIN = 64 << 20


def _ctx() -> AppContext:
    return AppContext.create(AppPaths.default())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="totem-sync")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("exchange")
    sub.add_parser("status")
    imp = sub.add_parser("import-penger")
    imp.add_argument("--folder", type=Path, default=None)
    args = parser.parse_args(argv)

    ctx = _ctx()
    try:
        if args.command == "exchange":
            raw = sys.stdin.read(MAX_STDIN + 1)
            if len(raw) > MAX_STDIN:
                return _fail("request too large")
            try:
                request = json.loads(raw or "{}")
                response = SyncEngine(ctx.db, ctx.settings).exchange(request)
            except (ValueError, SyncError) as exc:
                return _fail(str(exc))
            if request.get("changes") or request.get("profile"):
                ctx.paths.sync_stamp.touch()
            json.dump({"ok": True, **response}, sys.stdout, ensure_ascii=False)
            return 0
        if args.command == "status":
            json.dump({"ok": True, "version": SYNC_VERSION, "db": str(ctx.paths.database_file),
                       "items": sum(ctx.workspace.count(k) for k in ("note", "task", "project", "journal"))},
                      sys.stdout)
            return 0
        from totem.sync.penger_import import DEFAULT_DIR, import_penger

        report = import_penger(ctx, args.folder or DEFAULT_DIR)
        ctx.paths.sync_stamp.touch()
        print(report.summary())
        return 0
    finally:
        ctx.close()


def _fail(message: str) -> int:
    json.dump({"ok": False, "error": message}, sys.stdout)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
