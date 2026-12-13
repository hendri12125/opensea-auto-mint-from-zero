from __future__ import annotations

import argparse
import json
import sys

from .config import load_config
from .engine import MintEngine, preview_dict


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hen-mint",
        description="OpenSea SeaDrop auto mint. Default dry-run; eksekusi asli butuh flag eksplisit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "preview", "mint", "watch"):
        item = sub.add_parser(name)
        item.add_argument("--config", default="config.json")
        if name in ("mint", "watch"):
            item.add_argument("--execute", action="store_true", help="kirim transaksi asli")
            item.add_argument(
                "--i-understand-real-funds",
                action="store_true",
                help="konfirmasi bahwa transaksi memakai dana asli",
            )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(args.config)
        engine = MintEngine(config)
        if args.command == "doctor":
            print(json.dumps(engine.doctor(), indent=2))
        elif args.command == "preview":
            print(json.dumps(preview_dict(engine.preview()), indent=2))
        elif args.command in ("mint", "watch"):
            execute = bool(args.execute)
            if execute and not args.i_understand_real_funds:
                raise ValueError(
                    "mode execute wajib disertai --i-understand-real-funds"
                )
            result = (
                engine.mint(execute=execute)
                if args.command == "mint"
                else engine.watch(execute=execute)
            )
            print(json.dumps(result, indent=2))
            if any(item.get("status") == "failed" for item in result):
                return 1
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
