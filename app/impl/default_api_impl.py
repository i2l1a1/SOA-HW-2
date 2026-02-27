from uuid import UUID
from typing import Optional

from openapi_server.apis.default_api_base import BaseDefaultApi

from app.errors import ApiError
from openapi_server.models.product_create import ProductCreate
from openapi_server.models.product_response import ProductResponse
from openapi_server.models.product_update import ProductUpdate
from openapi_server.models.products_page import ProductsPage

from app.db import get_pool

PRODUCT_COLS = "id, name, description, price, stock, category, status, created_at, updated_at"


def _row_or_404(row, error_code: str = "PRODUCT_NOT_FOUND", message: str = "Товар не найден по ID"):
    if row is None:
        raise ApiError(error_code, message, status_code=404)
    return row


class DefaultApi(BaseDefaultApi):
    async def get_products(
            self,
            page: Optional[int] = 0,
            size: Optional[int] = 20,
            status: Optional[str] = None,
            category: Optional[str] = None,
    ) -> ProductsPage:
        page = page if page is not None else 0
        size = size if size is not None else 20
        pool = await get_pool()
        async with pool.acquire() as conn:
            where, args = [], []
            if status is not None:
                where.append(f"status = ${len(args) + 1}")
                args.append(status)
            if category is not None:
                where.append(f"category = ${len(args) + 1}")
                args.append(category)
            where_sql = " AND ".join(where) if where else "TRUE"
            total = await conn.fetchval(f"SELECT COUNT(*) FROM products WHERE {where_sql}", *args)
            args.extend([size, page * size])
            rows = await conn.fetch(
                f"SELECT {PRODUCT_COLS} FROM products WHERE {where_sql} ORDER BY created_at DESC "
                f"LIMIT ${len(args) - 1} OFFSET ${len(args)}",
                *args,
            )
        return ProductsPage(
            content=[_row_to_response(r) for r in rows],
            totalElements=total,
            page=page,
            size=size,
        )

    async def create_product(self, product_create: ProductCreate) -> ProductResponse:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                f"INSERT INTO products (name, description, price, stock, category, status) "
                f"VALUES ($1, $2, $3, $4, $5, $6) RETURNING {PRODUCT_COLS}",
                product_create.name,
                product_create.description,
                float(product_create.price),
                product_create.stock,
                product_create.category,
                product_create.status,
            )
        return _row_to_response(row)

    async def get_product(self, id: UUID) -> ProductResponse:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(f"SELECT {PRODUCT_COLS} FROM products WHERE id = $1", id)
        return _row_to_response(_row_or_404(row))

    async def update_product(self, id: UUID, product_update: ProductUpdate) -> ProductResponse:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                f"UPDATE products SET name=$2, description=$3, price=$4, stock=$5, category=$6, status=$7 "
                f"WHERE id=$1 RETURNING {PRODUCT_COLS}",
                id,
                product_update.name,
                product_update.description,
                float(product_update.price),
                product_update.stock,
                product_update.category,
                product_update.status,
            )
        return _row_to_response(_row_or_404(row))

    async def delete_product(self, id: UUID) -> None:
        pool = await get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("UPDATE products SET status = 'ARCHIVED' WHERE id = $1 RETURNING id", id)
        _row_or_404(row)


def _row_to_response(row) -> ProductResponse:
    return ProductResponse(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        price=float(row["price"]),
        stock=row["stock"],
        category=row["category"],
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
