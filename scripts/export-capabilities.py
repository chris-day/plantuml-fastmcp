"""Validate and export PlantUML's approved v2 capability bundle."""
from __future__ import annotations

import argparse
from pathlib import Path

from plantuml_fastmcp.capabilities import build_release_bundle, export_bundle


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.output_dir:
        files = export_bundle(args.output_dir)
        print(f"exported {len(files)} files to {args.output_dir}")
    else:
        files = build_release_bundle()
        print(f"validated {len(files)} bundle files")


if __name__ == "__main__":
    main()
