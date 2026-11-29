"""Application logging defaults."""

import logging


def configure_logging() -> None:
    """Configure concise, timestamped logs without exposing credentials."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
