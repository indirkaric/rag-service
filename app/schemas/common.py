"""Shapes shared by several resources."""

from pydantic import BaseModel


class Page[T](BaseModel):
    """One page of a list: page counts from 0."""

    items: list[T]
    total: int
    page: int
    size: int
