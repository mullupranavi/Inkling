"""One place to configure logging for the API, jobs and CLI scripts."""
import logging

from app.core.config import get_settings


def setup_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level.upper(),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    # httpx is chatty at INFO; keep our own logs readable.
    logging.getLogger("httpx").setLevel(logging.WARNING)
