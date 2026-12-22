"""Aggregated API v1 router for StockMaster."""

from fastapi import APIRouter

from stockmaster.api.v1 import (
    admin,
    analytics,
    auth,
    catalog,
    commerce_ext,
    enterprise_ext,
    enterprise_ops_p4,
    executive_security,
    finance_activity,
    fulfillment,
    health,
    intelligence,
    intelligence_p4,
    inventory,
    invoices,
    kitting_capacity,
    landed_cost,
    operations_p4,
    partners,
    procurement_ext,
    products,
    purchases,
    quality_control,
    reports,
    rma_pricing,
    sales,
    tenants,
    users,
    valuation,
    warehouse_ops,
    warehouse_p4,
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
api_router.include_router(rma_pricing.router)
api_router.include_router(finance_activity.router)
api_router.include_router(warehouse_ops.router)
api_router.include_router(commerce_ext.router)
api_router.include_router(kitting_capacity.router)
api_router.include_router(enterprise_ext.router)
api_router.include_router(intelligence_p4.router)
api_router.include_router(warehouse_p4.router)
api_router.include_router(operations_p4.router)
api_router.include_router(quality_control.router)
api_router.include_router(enterprise_ops_p4.router)
api_router.include_router(landed_cost.router)
api_router.include_router(executive_security.router)
