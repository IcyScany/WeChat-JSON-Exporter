from __future__ import annotations

import argparse
from datetime import datetime, time
from pathlib import Path

from .exporter import export_json
from .sources import WeChat4LocalSource


def _datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wechat-json-exporter")
    parser.add_argument("--account", type=Path, help="WeChat 4.x account directory")
    parser.add_argument("--conversation", required=True, help="Conversation id")
    parser.add_argument(
        "--output",
        nargs="?",
        type=Path,
        default=Path("data") / "chat.json",
        help="Destination JSON path (default: data/chat.json)",
    )
    parser.add_argument("--start", type=_datetime)
    parser.add_argument("--end", type=_datetime)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        source = WeChat4LocalSource(args.account)
        start = datetime.combine(args.start.date(), time.min) if args.start else None
        end = datetime.combine(args.end.date(), time.max) if args.end else None
        output, count = export_json(source, args.conversation, args.output, start, end)
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}")
        return 1
    finally:
        if "source" in locals():
            source.close()
    print(f"Created {output} ({count} messages)")
    return 0
