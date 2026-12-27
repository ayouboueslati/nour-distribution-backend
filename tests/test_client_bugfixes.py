import importlib
import pkgutil
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models
from app.core.config import settings
from app.core.errors import server_error
from app.models.base import Base, BaseModel
from app.models.category import Category
from app.models.client import Client, ClientType
from app.models.document import DocumentStatus, DocumentType
from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.client import ClientCreate, ClientTypeEnum
from app.schemas.document import DocumentCreate, DocumentItemCreate, DocumentTypeEnum
from app.schemas.product import ProductAdminResponse, ProductPublicResponse
from app.services.client_service import ClientService
from app.services.document_service import DocumentService
from app.services.pdf_service import PDFService


@pytest.fixture()
def db_session():
    # Ensure all models are registered
    for m in pkgutil.iter_modules(app.models.__path__):
        importlib.import_module(f"app.models.{m.name}")

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_task1_all_models_have_updated_at_defaults():
    for m in pkgutil.iter_modules(app.models.__path__):
        importlib.import_module(f"app.models.{m.name}")

    assert BaseModel.__table__ if False else True
    for table_name, table in Base.metadata.tables.items():
        if "updated_at" in table.c:
            col = table.c["updated_at"]
            assert col.server_default is not None, f"{table_name}.updated_at missing server_default"
            assert col.onupdate is not None, f"{table_name}.updated_at missing onupdate"


def test_task1_migration_covers_clients_and_remaining_tables():
    mod = importlib.import_module("migrations.versions.a1b2c3d4e5f6_fix_remaining_updated_at_defaults")
    expected = {
        "clients",
        "admin_notifications",
        "stock_alerts",
        "document_items",
        "document_history",
        "payments",
        "delivery_notes",
        "delivery_note_items",
    }
    assert expected.issubset(set(mod.TABLES))


def test_task2_create_b2c_and_b2b_clients(db_session):
    service = ClientService(db_session)

    b2c = service.create_client(
        ClientCreate(
            type=ClientTypeEnum.B2C,
            first_name="Marie",
            last_name="Dupont",
            phone="+21622000111",
            email="marie@example.com",
            address="Tunis",
        )
    )
    assert b2c.id is not None
    assert b2c.type == ClientType.B2C
    assert b2c.updated_at is not None

    b2b = service.create_client(
        ClientCreate(
            type=ClientTypeEnum.B2B,
            company_name="Salon Nour",
            fiscal_id="1234567/A",
            phone="+21671000222",
            email="contact@salonnour.tn",
            address="Ariana",
            payment_method="virement",
        )
    )
    assert b2b.id is not None
    assert b2b.type == ClientType.B2B
    assert b2b.updated_at is not None

    with pytest.raises(ValueError, match="already exists"):
        service.create_client(
            ClientCreate(
                type=ClientTypeEnum.B2C,
                first_name="Dup",
                last_name="Phone",
                phone="+21622000111",
                address="Tunis",
            )
        )


def test_task3_server_error_hides_raw_exception():
    exc = server_error(RuntimeError("SENSITIVE SQL DATA client_phone=12345"), "test context")
    assert exc.status_code == 500
    assert "SENSITIVE" not in exc.detail
    assert "client_phone" not in exc.detail


def test_task8_public_product_schema_hides_available_quantity():
    assert "available_quantity" not in ProductPublicResponse.model_fields
    assert "in_stock" in ProductPublicResponse.model_fields
    assert "available_quantity" in ProductAdminResponse.model_fields


def test_task10_create_standalone_devis_and_pdf(db_session):
    cat = Category(name="Perruques", slug="perruques")
    sup = Supplier(company_name="Fournisseur Test")
    db_session.add_all([cat, sup])
    db_session.flush()

    product = Product(
        name="Brésilien 24 pouces",
        sku="BR-24",
        category_id=cat.id,
        supplier_id=sup.id,
        stock_quantity=50,
        reserved_quantity=0,
        description="Cheveux naturels qualité pro",
    )
    client = Client(
        type=ClientType.B2B,
        company_name="Salon Test",
        phone="+21655111222",
        address="Megrine",
    )
    db_session.add_all([product, client])
    db_session.commit()

    doc_service = DocumentService(db_session)
    now = datetime.now(timezone.utc)
    devis = doc_service.create_standalone_devis(
        DocumentCreate(
            type=DocumentTypeEnum.DEVIS,
            client_id=client.id,
            order_id=None,
            issue_date=now,
            due_date=now + timedelta(days=30),
            items=[
                DocumentItemCreate(
                    product_id=product.id,
                    quantity=2,
                    unit_price=100.0,
                    discount_percent=0.0,
                    tax_percent=19.0,
                )
            ],
            subtotal=0.0,  # Should be recomputed server-side
            discount=10.0,
            shipping_fee=5.0,
            tax_amount=0.0,
            total_amount=0.0,
            notes="Test standalone devis",
        )
    )

    assert devis.type == DocumentType.DEVIS
    assert devis.order_id is None
    assert devis.status == DocumentStatus.EN_ATTENTE
    assert devis.document_number is not None
    assert devis.subtotal == 200.0
    net_ht = 190.0
    expected_tax = round(net_ht * settings.TVA_RATE, 3)
    assert devis.tax_amount == expected_tax
    assert devis.total_amount == round(net_ht + expected_tax + 5.0, 3)
    assert len(devis.items) == 1

    pdf_bytes = PDFService().generate_pdf(devis)
    assert pdf_bytes and len(pdf_bytes) > 100
