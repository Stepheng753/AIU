"""Keep credentials out of the logs. WebSocket URLs carry the login token in the query."""
import logging
import re

SECRET_PARAM = re.compile(r"((?:token|key)=)[^&\s\"']+")


def redact(value):
    return SECRET_PARAM.sub(r"\1[redacted]", value) if isinstance(value, str) else value


class RedactSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(redact(arg) for arg in record.args)
        return True


def configure() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    # uvicorn logs the full WebSocket path, query string included
    for name in ("uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        if not any(isinstance(f, RedactSecrets) for f in logger.filters):
            logger.addFilter(RedactSecrets())
    # These log request URLs or raw frames at lower levels
    for name in ("httpx", "httpcore", "websockets"):
        logging.getLogger(name).setLevel(logging.WARNING)
