"""Command-line entry point: ``totem`` or ``python -m totem``."""

from __future__ import annotations

import argparse
import os
import sys

from totem import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="totem", description="TOTEM — a local-first personal workspace.")
    parser.add_argument("--version", action="version", version=f"TOTEM {__version__}")
    parser.add_argument(
        "--home",
        metavar="DIR",
        help="Use DIR for all data and settings (a separate, throwaway workspace).",
    )
    args, qt_args = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    if args.home:
        os.environ["TOTEM_HOME"] = args.home

    from totem.app.application import run

    return run([sys.argv[0], *qt_args])


if __name__ == "__main__":
    raise SystemExit(main())
