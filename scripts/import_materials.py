"""Standalone material exporter. Requires only requirements-importer.txt."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from techlingo_importer.importer import ImportError, run_import


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Destination directory")
    parser.add_argument("--url", action="append", required=True, help="Microsoft Learn path or module URL; repeatable")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--include-content", action="store_true", help="Export lesson text you have permission to copy")
    parser.add_argument("--images", action="store_true", help="Include images you have permission to copy")
    args = parser.parse_args()
    try:
        run_import(args.output, args.url, dry_run=args.dry_run, refresh=args.refresh, content=args.include_content, images=args.images)
    except (ImportError, OSError) as exc:
        parser.exit(1, f"Import failed: {exc}\n")


if __name__ == "__main__":
    main()
