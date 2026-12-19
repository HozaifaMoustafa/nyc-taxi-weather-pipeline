"""Project-wide logging, same line shape as scripts/download.sh.

    2026-12-19T10:15:02Z | INFO  | profile | message

Logs go to stderr so stdout stays free for data (the same rule as the bash script).
"""

import logging
import sys
import time


def get_logger(component: str, level: int = logging.INFO) -> logging.Logger:
    """Return a logger that prints `UTC-timestamp | LEVEL | component | message`."""
    logger = logging.getLogger(component)
    if not logger.handlers:  # calling get_logger twice must not print every line twice
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
        formatter.converter = time.gmtime  # UTC, not the machine's local time
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False
    logger.setLevel(level)
    return logger
