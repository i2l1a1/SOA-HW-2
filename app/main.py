import logging
import sys
from contextlib import asynccontextmanager
from typing import Optional

logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
sys.path.insert(0, "generated/src")

from fastapi import FastAPI, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from openapi_server.apis.default_api import router as DefaultApiRouter
from openapi_server.models.products_page import ProductsPage

from app.auth_middleware import AuthMiddleware
from app.auth_router import router as auth_router
from app.db import close_pool
from app.errors import ApiError
from app.impl.default_api_impl import DefaultApi
from app.logging_middleware import RequestLoggingMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_pool()


app = FastAPI(title="Marketplace API", version="1.0.0", lifespan=lifespan)
app.add_middleware(AuthMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.include_router(auth_router)


@app.exception_handler(ApiError)
async def api_error_handler(request, exc: ApiError):
    body = {"error_code": exc.error_code, "message": exc.message}
    if exc.details is not None:
        body["details"] = exc.details
    else:
        body["details"] = None
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc: RequestValidationError):
    errors = []
    for e in exc.errors():
        field = ".".join(str(x) for x in e["loc"])
        errors.append({"field": field, "message": e["msg"]})
    return JSONResponse(
        status_code=400,
        content={
            "error_code": "VALIDATION_ERROR",
            "message": "Ошибка валидации входных данных",
            "details": {"errors": errors},
        },
    )


@app.get(
    "/products",
    response_model=ProductsPage,
    response_model_by_alias=True,
    tags=["default"],
    summary="Список товаров с пагинацией и фильтрацией",
)
async def get_products(
        page: int = Query(0, ge=0, description="Номер страницы (начиная с 0)"),
        size: int = Query(20, ge=1, description="Размер страницы"),
        status: Optional[str] = Query(None),
        category: Optional[str] = Query(None),
) -> ProductsPage:
    return await DefaultApi().get_products(page=page, size=size, status=status, category=category)


app.include_router(DefaultApiRouter)
