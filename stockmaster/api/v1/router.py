"""Aggregated API v1 router for StockMaster."""

from fastapi import APIRouter

from stockmaster.api.v1 import (
    admin,
    analytics,
    auth,
    catalog,
    fulfillment,
    health,
    intelligence,
    inventory,
    invoices,
    partners,
    procurement_ext,
    products,
    purchases,
    reports,
    sales,
    tenants,
    users,
    valuation,
    warehouses,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(catalog.router)
api_router.include_router(products.router)
api_router.include_router(partners.router)
api_router.include_router(warehouses.router)
api_router.include_router(inventory.router)
api_router.include_router(purchases.router)
api_router.include_router(sales.router)
api_router.include_router(invoices.router)
api_router.include_router(analytics.router)
api_router.include_router(intelligence.router)
api_router.include_router(reports.router)
api_router.include_router(admin.router)
api_router.include_router(tenants.router)
api_router.include_router(fulfillment.router)
api_router.include_router(valuation.router)
api_router.include_router(procurement_ext.router)
