from enum import StrEnum
from math import ceil
from typing import Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field

T = TypeVar("T")


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1)
    size: int = Field(default=20, ge=1, le=100)
    sort_by: str | None = None
    order: SortOrder = SortOrder.ASC

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


def get_page_params(
    page: int = Query(default=1, ge=1, description="Numéro de page (>= 1)"),
    size: int = Query(default=20, ge=1, le=100, description="Éléments par page (1 à 100)"),
    sort_by: str | None = Query(default=None, description="Champ de tri"),
    order: SortOrder = Query(default=SortOrder.ASC, description="Sens du tri (asc ou desc)"),
) -> PageParams:
    return PageParams(page=page, size=size, sort_by=sort_by, order=order)


class PagedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    size: int = Field(ge=1)
    total_pages: int = Field(ge=0)

    @classmethod
    def create(
        cls,
        items: list[T],
        total: int,
        params: PageParams,
    ) -> "PagedResponse[T]":
        total_pages = ceil(total / params.size) if total > 0 else 0
        return cls(
            items=items,
            total=total,
            page=params.page,
            size=params.size,
            total_pages=total_pages,
        )
