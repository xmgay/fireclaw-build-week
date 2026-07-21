from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from fireclaw_memory.cli import main  # noqa: E402


if __name__ == "__main__":
    arguments = sys.argv[1:]
    command = arguments[0] if arguments else None
    if command in {"full", "demo", "memory"}:
        main(arguments)
    else:
        main(["full", *arguments])
