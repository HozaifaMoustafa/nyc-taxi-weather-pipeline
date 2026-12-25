"""Turn a study-notes page into a phone-sized PDF. Needs Chrome or Chromium.

Usage: python docs/notes/pdf/build.py weeks-1-7
Reads:  docs/notes/pdf/pages/weeks-1-7.html
Writes: docs/notes/pdf/weeks-1-7.pdf
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("google-chrome", "chromium", "chromium-browser")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    page = HERE / "pages" / f"{sys.argv[1]}.html"
    if not page.exists():
        raise SystemExit(f"page not found: {page}")
    chrome = os.environ.get("CHROME") or next(filter(None, map(shutil.which, NAMES)), None)
    if not chrome:
        raise SystemExit("Chrome not found: set CHROME to its path")
    out = HERE / f"{page.stem}.pdf"
    command = [chrome, "--headless", "--no-pdf-header-footer", "--virtual-time-budget=5000"]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        command.append("--no-sandbox")  # Chrome refuses to run as root without it
    command += [f"--print-to-pdf={out}", page.as_uri()]
    subprocess.run(command, check=True, capture_output=True, timeout=60)
    print(out)


if __name__ == "__main__":
    main()
