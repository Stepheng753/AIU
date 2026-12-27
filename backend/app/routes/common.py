import logging
from contextlib import contextmanager

from fastapi import Request

from ..errors import ApiError

log = logging.getLogger("aiu")


def json_body(request: Request):
    return request.scope.get("aiu.body")


def fields(body, *names) -> list:
    """Pick fields from a JSON body. A missing body is a server error, as before."""
    if body is None:
        raise TypeError("request has no JSON body")
    source = body if isinstance(body, dict) else {}
    return [source.get(name) for name in names]


def blank(value) -> bool:
    """JavaScript falsiness, which the API's validation rules are defined by."""
    return value is None or value is False or (isinstance(value, (str, int, float)) and not value)


def text_value(value):
    """Allow scalars into TEXT columns; reject objects and arrays."""
    if isinstance(value, (dict, list)):
        raise TypeError("expected a scalar value")
    return value


@contextmanager
def guard(label: str, message: str = "Internal server error"):
    """Turn unexpected failures into this endpoint's 500 response."""
    try:
        yield
    except ApiError:
        raise
    except Exception:
        log.exception(label)
        raise ApiError(500, message) from None
