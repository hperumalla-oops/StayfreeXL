from __future__ import annotations

from typing import Any


class ServiceError(Exception):
    def __init__(self, status: int, message: str, **extra: Any):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra


def not_found(what: str = "Not found") -> ServiceError:
    return ServiceError(404, what)


def conflict(message: str, **extra: Any) -> ServiceError:
    return ServiceError(409, message, **extra)
