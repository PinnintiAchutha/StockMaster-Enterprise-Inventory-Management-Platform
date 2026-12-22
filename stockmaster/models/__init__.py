"""ORM model registry for StockMaster."""

from stockmaster.models.audit import (
    AuditLog,
    LoginHistory,
    Notification,
    ReportExecution,
    SystemSetting,
)
from stockmaster.models.batch import ProductBatch, SerialNumber
from stockmaster.models.branch import Branch
from stockmaster.models.catalog import Brand, Category, DiscountRule, TaxRate
from stockmaster.models.inventory import (
    InventoryItem,
    StockAdjustment,
    StockMovement,
    StockReconciliation,
    StockTransfer,
    StockTransferItem,
)
from stockmaster.models.invoice import Invoice, InvoiceLine
from stockmaster.models.partner import Customer, Supplier
from stockmaster.models.product import Product, ProductBarcode
from stockmaster.models.purchase import (
    GoodsReceipt,
    PurchaseItem,
    PurchaseOrder,
    SupplierPayment,
)
from stockmaster.models.role import Permission, Role, RolePermission
from stockmaster.models.sales import (
    CustomerPayment,
    GoodsDispatch,
    SalesItem,
    SalesOrder,
    StockReturn,
)
from stockmaster.models.tenant import BranchBudget, Organization, TenantBranchLink
from stockmaster.models.user import User
from stockmaster.models.warehouse import Warehouse, WarehouseBin, WarehouseZone

__all__ = [
    "AuditLog",
    "LoginHistory",
    "Notification",
    "ReportExecution",
    "SystemSetting",
    "ProductBatch",
    "SerialNumber",
    "Branch",
    "Brand",
    "Category",
    "DiscountRule",
    "TaxRate",
    "InventoryItem",
    "StockAdjustment",
    "StockMovement",
    "StockReconciliation",
    "StockTransfer",
    "StockTransferItem",
    "Invoice",
    "InvoiceLine",
    "Customer",
    "Supplier",
    "Product",
    "ProductBarcode",
    "GoodsReceipt",
    "PurchaseItem",
    "PurchaseOrder",
    "SupplierPayment",
    "Permission",
    "Role",
    "RolePermission",
    "BranchBudget",
    "Organization",
    "TenantBranchLink",
    "CustomerPayment",
    "GoodsDispatch",
    "SalesItem",
    "SalesOrder",
    "StockReturn",
    "User",
    "Warehouse",
    "WarehouseBin",
    "WarehouseZone",
]
