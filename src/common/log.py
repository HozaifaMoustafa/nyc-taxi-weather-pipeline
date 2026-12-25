"""One log format for every script, the same as scripts/download.sh."""

import logging
import time


def setup_logging():
    logging.Formatter.converter = time.gmtime  # timestamps in UTC
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-5s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
