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
from stockmaster.models.commerce_ext import (
    BarcodeScanEvent,
    BarcodeScanSession,
    PriceList,
    PriceListItem,
    ProductVariant,
    VendorContract,
)
from stockmaster.models.enterprise_ext import (
    ConsignmentStock,
    DashboardWidgetConfig,
    DropShipOrder,
    SavedFilterView,
)
from stockmaster.models.finance_activity import FinancialJournalEntry, FinancialReconciliationRun
from stockmaster.models.fulfillment import Backorder, BinInventory, StockReservation
from stockmaster.models.inventory import (
    InventoryItem,
    StockAdjustment,
    StockMovement,
    StockReconciliation,
    StockTransfer,
    StockTransferItem,
)
from stockmaster.models.invoice import Invoice, InvoiceLine
from stockmaster.models.kitting import DockAppointment, KitComponent, KitDefinition
from stockmaster.models.landed_cost import (
    CurrencyRate,
    LandedCostAllocationLine,
    LandedCostVoucher,
)
from stockmaster.models.partner import Customer, Supplier
from stockmaster.models.procurement_budget import CustomerCreditReview, DepartmentPurchaseBudget
from stockmaster.models.procurement_ext import (
    PurchaseApprovalPolicy,
    PurchaseApprovalRequest,
    SupplierLeadTimeLog,
)
from stockmaster.models.product import Product, ProductBarcode
from stockmaster.models.purchase import (
    GoodsReceipt,
    PurchaseItem,
    PurchaseOrder,
    SupplierPayment,
)
from stockmaster.models.quality_control import (
    QualityDefectRecord,
    QualityInspectionLot,
    SupplierComplianceDoc,
    SupplierRebateAgreement,
)
from stockmaster.models.rma_fulfillment import FulfillmentWave, RMARequest, TieredDiscountRule
from stockmaster.models.role import Permission, Role, RolePermission
from stockmaster.models.sales import (
    CustomerPayment,
    GoodsDispatch,
    SalesItem,
    SalesOrder,
    StockReturn,
)
from stockmaster.models.sales_commission import (
    AlertRuleDefinition,
    SalesCommissionLedger,
    SalesCommissionRule,
    SalesTerritory,
)
from stockmaster.models.tenant import BranchBudget, Organization, TenantBranchLink
from stockmaster.models.user import User
from stockmaster.models.valuation import (
    BatchQuarantine,
    InventoryCostLayer,
    SerialLifecycleEvent,
    ValuationSnapshot,
)
from stockmaster.models.warehouse import Warehouse, WarehouseBin, WarehouseZone
from stockmaster.models.warehouse_p4 import PackingSlip, WarehouseAuditItem, WarehouseAuditSession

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
    "BarcodeScanEvent",
    "BarcodeScanSession",
    "PriceList",
    "PriceListItem",
    "ProductVariant",
    "VendorContract",
    "ConsignmentStock",
    "DashboardWidgetConfig",
    "DropShipOrder",
    "SavedFilterView",
    "FinancialJournalEntry",
    "FinancialReconciliationRun",
    "Backorder",
    "BinInventory",
    "StockReservation",
    "InventoryItem",
    "StockAdjustment",
    "StockMovement",
    "StockReconciliation",
    "StockTransfer",
    "StockTransferItem",
    "Invoice",
    "InvoiceLine",
    "DockAppointment",
    "KitComponent",
    "KitDefinition",
    "Customer",
    "Supplier",
    "Product",
    "ProductBarcode",
    "CustomerCreditReview",
    "DepartmentPurchaseBudget",
    "PurchaseApprovalPolicy",
    "PurchaseApprovalRequest",
    "SupplierLeadTimeLog",
    "GoodsReceipt",
    "PurchaseItem",
    "PurchaseOrder",
    "SupplierPayment",
    "FulfillmentWave",
    "RMARequest",
    "TieredDiscountRule",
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
    "BatchQuarantine",
    "InventoryCostLayer",
    "SerialLifecycleEvent",
    "ValuationSnapshot",
    "Warehouse",
    "WarehouseBin",
    "WarehouseZone",
    "PackingSlip",
    "WarehouseAuditItem",
    "WarehouseAuditSession",
    "QualityDefectRecord",
    "QualityInspectionLot",
    "SupplierComplianceDoc",
    "SupplierRebateAgreement",
    "AlertRuleDefinition",
    "SalesCommissionLedger",
    "SalesCommissionRule",
    "SalesTerritory",
    "CurrencyRate",
    "LandedCostAllocationLine",
    "LandedCostVoucher",
]
