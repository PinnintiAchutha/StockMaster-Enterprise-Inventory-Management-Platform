"""Deterministic offline sample dataset seeder for StockMaster."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from stockmaster.core.constants import StockMovementType
from stockmaster.db.init_db import init_database
from stockmaster.db.session import transactional_session
from stockmaster.models import (
    Branch,
    Brand,
    Category,
    Customer,
    Product,
    ProductBatch,
    Supplier,
    Warehouse,
    WarehouseBin,
    WarehouseZone,
)
from stockmaster.schemas.purchase import (
    GoodsReceiptCreate,
    PurchaseItemCreate,
    PurchaseOrderCreate,
    ReceiveItemInput,
)
from stockmaster.schemas.sales import (
    DispatchItemInput,
    GoodsDispatchCreate,
    SalesItemCreate,
    SalesOrderCreate,
)
from stockmaster.services.inventory_service import InventoryService
from stockmaster.services.purchase_service import PurchaseService
from stockmaster.services.sales_service import SalesService


def seed_sample_data(db: Session | None = None) -> None:
    """Populate realistic enterprise inventory data locally without external APIs."""
    init_database(db)

    with transactional_session(db) as session:
        if session.query(Product).count() > 0:
            return

        west_branch = Branch(
            code="WEST",
            name="West Coast Distribution",
            city="San Francisco",
            country="USA",
            currency="USD",
        )
        session.add(west_branch)
        session.flush()

        wh_main = session.query(Warehouse).filter_by(code="WH-MAIN").one()
        wh_west = Warehouse(
            code="WH-WEST",
            name="West Coast Fulfillment Hub",
            branch_id=west_branch.id,
            city="San Francisco",
            country="USA",
            total_capacity_units=75000,
        )
        session.add(wh_west)
        session.flush()

        zone_a = WarehouseZone(warehouse_id=wh_main.id, code="Z-A", name="General Picking", zone_type="picking")
        zone_b = WarehouseZone(warehouse_id=wh_main.id, code="Z-B", name="Cold Storage", zone_type="cold")
        session.add_all([zone_a, zone_b])
        session.flush()
        session.add_all(
            [
                WarehouseBin(zone_id=zone_a.id, code="A-01-01", aisle="A", rack="01", shelf="01"),
                WarehouseBin(zone_id=zone_a.id, code="A-01-02", aisle="A", rack="01", shelf="02"),
                WarehouseBin(zone_id=zone_b.id, code="B-01-01", aisle="B", rack="01", shelf="01"),
            ]
        )

        categories = [
            Category(code="ELEC", name="Electronics & Hardware"),
            Category(code="OFFICE", name="Office Supplies"),
            Category(code="PACK", name="Packaging Materials"),
            Category(code="SAFETY", name="Safety & PPE"),
            Category(code="PHARMA", name="Perishable & Medical"),
        ]
        brands = [
            Brand(code="ACME", name="Acme Industrial", country="USA"),
            Brand(code="NEXUS", name="Nexus Tech", country="Germany"),
            Brand(code="VANGUARD", name="Vanguard Safety", country="UK"),
            Brand(code="ECO", name="EcoPack Solutions", country="Canada"),
        ]
        session.add_all(categories + brands)
        session.flush()

        suppliers = [
            Supplier(
                code="SUP-001",
                name="Global Tech Distributors",
                contact_person="Elena Rostova",
                email="orders@globaltech.local",
                phone="+1-555-0101",
                city="Chicago",
                country="USA",
                payment_terms_days=30,
                rating=Decimal("4.85"),
            ),
            Supplier(
                code="SUP-002",
                name="Apex Packaging & Supplies",
                contact_person="Marcus Vance",
                email="sales@apexpack.local",
                phone="+1-555-0102",
                city="Dallas",
                country="USA",
                payment_terms_days=15,
                rating=Decimal("4.60"),
            ),
            Supplier(
                code="SUP-003",
                name="MedSupply International",
                contact_person="Dr. Sarah Lin",
                email="supply@medsupply.local",
                phone="+1-555-0103",
                city="Boston",
                country="USA",
                payment_terms_days=45,
                rating=Decimal("4.92"),
            ),
        ]
        customers = [
            Customer(
                code="CUST-001",
                name="Metro Retail Group",
                customer_type="wholesale",
                contact_person="David Chen",
                email="procurement@metroretail.local",
                city="New York",
                country="USA",
                credit_limit=Decimal("50000.00"),
            ),
            Customer(
                code="CUST-002",
                name="Pacific Logistics Corp",
                customer_type="business",
                contact_person="Sophia Patel",
                email="ops@pacificlogistics.local",
                city="Seattle",
                country="USA",
                credit_limit=Decimal("75000.00"),
            ),
        ]
        session.add_all(suppliers + customers)
        session.flush()

        sample_products = [
            ("SKU-EL-001", "Wireless Barcode Scanner Pro", categories[0].id, brands[1].id, "85.00", "149.00", 15, 200, 25, False),
            ("SKU-EL-002", "Thermal Label Printer 4x6", categories[0].id, brands[1].id, "120.00", "219.00", 10, 150, 20, False),
            ("SKU-EL-003", "Industrial Handheld Terminal", categories[0].id, brands[0].id, "320.00", "549.00", 5, 80, 10, False),
            ("SKU-OF-001", "Thermal Shipping Labels (1000pk)", categories[1].id, brands[3].id, "12.50", "24.99", 40, 1000, 80, False),
            ("SKU-PK-001", "Heavy Duty Corrugated Box 18x12x12", categories[2].id, brands[3].id, "1.80", "3.50", 100, 5000, 250, False),
            ("SKU-PK-002", "Industrial Stretch Wrap Roll", categories[2].id, brands[3].id, "14.00", "26.00", 25, 400, 50, False),
            ("SKU-SF-001", "ANSI Cut-Resistant Gloves", categories[3].id, brands[2].id, "6.50", "14.99", 30, 600, 60, False),
            ("SKU-SF-002", "High-Visibility Safety Vest", categories[3].id, brands[2].id, "8.00", "18.50", 20, 500, 40, False),
            ("SKU-PH-001", "Sterile First Aid Kit", categories[4].id, brands[2].id, "22.00", "45.00", 15, 300, 30, True),
            ("SKU-PH-002", "Cold-Chain Gel Pack 500g", categories[4].id, brands[0].id, "2.50", "6.00", 50, 1500, 100, True),
        ]
        created_products: list[Product] = []
        for sku, name, cat_id, br_id, p_price, s_price, min_s, max_s, reord, perish in sample_products:
            p = Product(
                sku=sku,
                name=name,
                category_id=cat_id,
                brand_id=br_id,
                purchase_price=Decimal(p_price),
                selling_price=Decimal(s_price),
                tax_percent=Decimal("10.000"),
                min_stock=min_s,
                max_stock=max_s,
                reorder_level=reord,
                reorder_quantity=max(20, reord * 2),
                is_perishable=perish,
                is_batch_tracked=perish,
            )
            session.add(p)
            created_products.append(p)
        session.flush()

        inv_svc = InventoryService(session)
        for idx, p in enumerate(created_products):
            qty_main = 80 if idx % 3 != 0 else 8  # create some low stock items naturally
            inv_svc.apply_stock_change(
                product_id=p.id,
                warehouse_id=wh_main.id,
                quantity_delta=qty_main,
                movement_type=StockMovementType.INITIAL_STOCK,
                unit_cost=p.purchase_price,
                notes="Initial enterprise seed stock",
            )
            inv_svc.apply_stock_change(
                product_id=p.id,
                warehouse_id=wh_west.id,
                quantity_delta=35,
                movement_type=StockMovementType.INITIAL_STOCK,
                unit_cost=p.purchase_price,
                notes="West hub initial stock",
            )
            if p.is_perishable:
                session.add(
                    ProductBatch(
                        product_id=p.id,
                        warehouse_id=wh_main.id,
                        batch_number=f"LOT-{p.sku}-01",
                        manufacturing_date=date.today() - timedelta(days=90),
                        expiry_date=date.today() + timedelta(days=15),
                        initial_quantity=qty_main,
                        remaining_quantity=qty_main,
                        unit_cost=p.purchase_price,
                    )
                )

        po_svc = PurchaseService(session)
        po = po_svc.create_purchase_order(
            PurchaseOrderCreate(
                supplier_id=suppliers[0].id,
                warehouse_id=wh_main.id,
                expected_delivery_date=date.today() + timedelta(days=5),
                items=[
                    PurchaseItemCreate(
                        product_id=created_products[0].id,
                        quantity_ordered=40,
                        unit_cost=created_products[0].purchase_price,
                        tax_percent=Decimal("10.0"),
                    ),
                    PurchaseItemCreate(
                        product_id=created_products[1].id,
                        quantity_ordered=25,
                        unit_cost=created_products[1].purchase_price,
                        tax_percent=Decimal("10.0"),
                    ),
                ],
                notes="Quarterly hardware restock",
            )
        )
        po_svc.receive_goods(
            po.id,
            GoodsReceiptCreate(
                items=[
                    ReceiveItemInput(purchase_item_id=po.items[0].id, quantity_received=40),
                    ReceiveItemInput(purchase_item_id=po.items[1].id, quantity_received=25),
                ],
                notes="Full delivery received in good condition",
            ),
        )

        so_svc = SalesService(session)
        so = so_svc.create_sales_order(
            SalesOrderCreate(
                customer_id=customers[0].id,
                warehouse_id=wh_main.id,
                items=[
                    SalesItemCreate(product_id=created_products[1].id, quantity_ordered=10),
                    SalesItemCreate(product_id=created_products[4].id, quantity_ordered=25),
                ],
                notes="Priority wholesale shipment",
            )
        )
        so_svc.dispatch_goods(
            so.id,
            GoodsDispatchCreate(
                items=[
                    DispatchItemInput(sales_item_id=so.items[0].id, quantity_dispatched=10),
                    DispatchItemInput(sales_item_id=so.items[1].id, quantity_dispatched=25),
                ],
                carrier="FedEx Freight",
                tracking_number="FX-99887766",
            ),
        )
