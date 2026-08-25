"""
CRUX Pydantic Schemas — shared building blocks.
"""
from typing import Generic, List, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Uniform paginated envelope used by every list endpoint."""
    total: int
    page: int
    page_size: int
    items: List[T]

    @property
    def pages(self) -> int:
        return (self.total + self.page_size - 1) // self.page_size if self.page_size else 0

    @classmethod
    def build(cls, items: List[T], total: int, pagination) -> "Page[T]":
        return cls(
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            items=items,
        )


class Message(BaseModel):
    """Simple acknowledgement body."""
    message: str


class IdResponse(BaseModel):
    id: str
    message: str = "ok"


def loaded(obj, attribute: str):
    """
    Read a relationship only if it is already loaded, else return None.

    Response models are validated after the request handler returns, so touching
    an unloaded relationship there triggers lazy IO from sync context - which
    raises MissingGreenlet under asyncio. This makes the eager-load the thing
    that decides whether a nested object is serialized, instead of a crash.
    """
    from sqlalchemy import inspect as sa_inspect
    from sqlalchemy.exc import NoInspectionAvailable

    try:
        state = sa_inspect(obj)
    except NoInspectionAvailable:
        return getattr(obj, attribute, None)

    if attribute in state.unloaded:
        return None
    return getattr(obj, attribute, None)


DANGEROUS_URL_SCHEMES = (
    "javascript:", "data:", "vbscript:", "file:", "about:", "blob:",
)


def normalise_link(value, field_name: str = "Link"):
    """
    Normalise a user-supplied link, rejecting anything that is not http(s).

    A bare `example.com/x` gets an https:// prefix, but `javascript:alert(1)`
    is rejected outright rather than prefixed - prefixing would leave a broken
    (if inert) link in the page.
    """
    if value is None or not str(value).strip():
        return None
    candidate = str(value).strip()
    lowered = candidate.lower()
    if lowered.startswith(DANGEROUS_URL_SCHEMES):
        raise ValueError(f"{field_name} must be an http(s) URL")
    if not lowered.startswith(("http://", "https://")):
        if ":" in candidate.split("/", 1)[0]:
            raise ValueError(f"{field_name} must be an http(s) URL")
        candidate = f"https://{candidate}"
    return candidate
