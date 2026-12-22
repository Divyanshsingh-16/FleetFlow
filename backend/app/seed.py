"""Development seed data for FleetFlow.

Creates two clearly-labeled demo companies with users, fleet, shipments, trips,
tracking points, maintenance, fuel and expenses so the UI can be explored
locally. Never run this against production data.

Usage:
    python -m app.seed            # create demo data if missing
    python -m app.seed --reset    # delete and recreate the demo companies
"""
from __future__ import annotations

import argparse
import random
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.permissions import PERMISSIONS, ROLE_DEFINITIONS
from app.core.security import hash_password
from app.models.fleet import Driver, Expense, FuelRecord, MaintenanceRecord, MaintenanceVendor, Vehicle
from app.models.logistics import Customer, DeliveryProof, Shipment, ShipmentStatusHistory, Trip, TripShipment, TripStop
from app.models.notifications import Notification
from app.models.tenancy import Company, CompanyMembership, Permission, Role, User
from app.models.tracking import Geofence, GpsDevice, GpsLocation

DEMO_PASSWORD = "Demo1234!"
DEMO_SLUGS = ("acme-demo", "globex-demo")
random.seed(42)


def _now() -> datetime:
    return datetime.now(UTC)


def _ensure_rbac(db: Session) -> None:
    existing = {p.code for p in db.execute(select(Permission)).scalars()}
    for definition in PERMISSIONS:
        if definition.code not in existing:
            db.add(Permission(code=definition.code, description=definition.description))
    db.flush()
    permissions = {p.code: p for p in db.execute(select(Permission)).scalars()}
    for code, definition in ROLE_DEFINITIONS.items():
        role = db.execute(select(Role).where(Role.code == code, Role.company_id.is_(None))).scalars().first()
        if role is None:
            role = Role(code=code, name=definition["name"], description=definition["description"], is_system=True)
            db.add(role)
            db.flush()
        role.permissions = [permissions[c] for c in sorted(definition["permissions"])]
    db.commit()


def _user(db: Session, email: str, name: str, *, active=True) -> User:
    user = db.execute(select(User).where(User.email == email)).scalars().first()
    if user is None:
        user = User(email=email, full_name=name, hashed_password=hash_password(DEMO_PASSWORD), is_active=active)
        db.add(user)
        db.flush()
    return user


def _membership(db: Session, company: Company, user: User, role_code: str, *, owner=False) -> CompanyMembership:
    membership = db.execute(
        select(CompanyMembership).where(CompanyMembership.company_id == company.id, CompanyMembership.user_id == user.id)
    ).scalars().first()
    role = db.execute(select(Role).where(Role.code == role_code, Role.company_id.is_(None))).scalars().first()
    if membership is None:
        membership = CompanyMembership(company_id=company.id, user_id=user.id, status="active", is_owner=owner)
        membership.roles.append(role)
        db.add(membership)
        db.flush()
    return membership


def _vehicle(db: Session, company: Company, registration: str, name: str, **kwargs) -> Vehicle:
    vehicle = Vehicle(
        company_id=company.id,
        registration_number=registration,
        name=name,
        vehicle_type=kwargs.get("vehicle_type", "truck"),
        manufacturer=kwargs.get("manufacturer", "Tata"),
        model=kwargs.get("model", "LPT 1613"),
        manufacturing_year=kwargs.get("manufacturing_year", 2021),
        fuel_type="diesel",
        capacity=kwargs.get("capacity", Decimal("7500")),
        capacity_unit="kg",
        current_odometer=kwargs.get("current_odometer", Decimal("45000")),
        registration_date=date.today() - timedelta(days=900),
        insurance_expiry=kwargs.get("insurance_expiry", date.today() + timedelta(days=120)),
        fitness_expiry=date.today() + timedelta(days=200),
        permit_expiry=kwargs.get("permit_expiry", date.today() + timedelta(days=25)),
        pollution_expiry=date.today() + timedelta(days=90),
        status=kwargs.get("status", "available"),
    )
    db.add(vehicle)
    db.flush()
    return vehicle


def _driver(db: Session, company: Company, name: str, license_number: str, *, user: User | None = None, status="available") -> Driver:
    driver = Driver(
        company_id=company.id,
        user_id=user.id if user else None,
        full_name=name,
        email=user.email if user else None,
        phone=f"+1-555-{random.randint(1000, 9999)}",
        address="45 Transport Nagar",
        license_number=license_number,
        license_type="commercial",
        license_expiry=date.today() + timedelta(days=random.choice([20, 180, 400])),
        joined_on=date.today() - timedelta(days=random.randint(100, 700)),
        status=status,
    )
    db.add(driver)
    db.flush()
    return driver


def _customer(db: Session, company: Company, code: str, name: str, *, user: User | None = None) -> Customer:
    customer = Customer(
        company_id=company.id,
        code=code,
        name=name,
        contact_name="Jordan Lee",
        email=f"{code.lower()}@example.com",
        phone="+1-555-0199",
        address=f"{random.randint(10, 900)} Commerce Way",
        city="Austin",
        country="USA",
        latitude=30.2672,
        longitude=-97.7431,
        user_id=user.id if user else None,
    )
    db.add(customer)
    db.flush()
    return customer


def _shipment(db: Session, company: Company, customer: Customer, number: str, *, status: str, created_days_ago=5, weight=800) -> Shipment:
    shipment = Shipment(
        company_id=company.id,
        shipment_number=number,
        customer_id=customer.id,
        pickup_address="101 Warehouse Blvd, Austin",
        pickup_latitude=30.2672,
        pickup_longitude=-97.7431,
        delivery_address=f"{random.randint(100, 900)} Market Street, Dallas",
        delivery_latitude=32.7767,
        delivery_longitude=-96.7970,
        cargo_description=random.choice(["Consumer electronics", "Apparel", "Industrial parts", "Frozen goods"]),
        cargo_weight=Decimal(weight),
        priority=random.choice(["normal", "high", "urgent", "low"]),
        expected_pickup_at=_now() - timedelta(days=created_days_ago),
        expected_delivery_at=_now() - timedelta(days=created_days_ago) + timedelta(days=2),
        status=status,
        created_at=_now() - timedelta(days=created_days_ago),
        delivered_at=_now() - timedelta(days=1) if status == "delivered" else None,
    )
    db.add(shipment)
    db.flush()
    db.add(ShipmentStatusHistory(shipment_id=shipment.id, to_status="draft", note="Seeded draft"))
    db.add(ShipmentStatusHistory(shipment_id=shipment.id, from_status="draft", to_status=status, note="Seeded"))
    return shipment


def _trip(db: Session, company: Company, number: str, vehicle: Vehicle, driver: Driver, shipments: list[Shipment], *, status: str, days_ago=2) -> Trip:
    start = _now() - timedelta(days=days_ago)
    trip = Trip(
        company_id=company.id,
        trip_number=number,
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        start_location="Austin hub",
        destination="Dallas hub",
        start_latitude=30.2672,
        start_longitude=-97.7431,
        destination_latitude=32.7767,
        destination_longitude=-96.7970,
        planned_distance_km=Decimal("320.5"),
        actual_distance_km=Decimal("328.4") if status == "completed" else None,
        estimated_start=start,
        estimated_arrival=start + timedelta(hours=7),
        actual_start=start if status in {"in_progress", "completed"} else None,
        actual_completion=start + timedelta(hours=7, minutes=20) if status == "completed" else None,
        status=status,
    )
    db.add(trip)
    db.flush()
    for index, shipment in enumerate(shipments):
        db.add(TripShipment(trip_id=trip.id, shipment_id=shipment.id, stop_order=index))
    db.add(TripStop(trip_id=trip.id, sequence=1, kind="pickup", address="Austin hub", latitude=30.2672, longitude=-97.7431, status="completed" if status != "scheduled" else "pending"))
    db.add(TripStop(trip_id=trip.id, sequence=2, kind="delivery", address="Dallas hub", latitude=32.7767, longitude=-96.7970, status="completed" if status == "completed" else "pending"))
    return trip


def _notification(db: Session, company: Company, user: User, kind: str, title: str, body: str) -> None:
    db.add(Notification(company_id=company.id, user_id=user.id, type=kind, title=title, body=body))


def _seed_company(db: Session, *, slug: str, name: str, admin_email: str, city: str) -> Company:
    company = Company(
        name=name, slug=slug, status="active", subscription_plan="professional",
        currency="USD", timezone="America/Chicago", contact_email=admin_email,
        settings={"demo": True, "overspeed_kmh": 100},
    )
    db.add(company)
    db.flush()

    admin = _user(db, admin_email, f"{name} Admin")
    _membership(db, company, admin, "company_admin", owner=True)

    dispatcher = _user(db, f"dispatcher@{slug.replace('-demo', '')}.demo", "Dana Dispatcher")
    _membership(db, company, dispatcher, "dispatcher")
    fleet = _user(db, f"fleet@{slug.replace('-demo', '')}.demo", "Fran Fleet")
    _membership(db, company, fleet, "fleet_manager")
    driver_user = _user(db, f"driver@{slug.replace('-demo', '')}.demo", "Drew Driver")
    _membership(db, company, driver_user, "driver")
    customer_user = _user(db, f"customer@{slug.replace('-demo', '')}.demo", "Casey Customer")
    _membership(db, company, customer_user, "customer")

    vehicles = [
        _vehicle(db, company, f"TX-{random.randint(1000, 9999)}", "Freightliner Cascadia", manufacturer="Freightliner", model="Cascadia", status="available"),
        _vehicle(db, company, f"TX-{random.randint(1000, 9999)}", "Volvo VNL", manufacturer="Volvo", model="VNL", capacity=Decimal("9000")),
        _vehicle(db, company, f"TX-{random.randint(1000, 9999)}", "Ford Transit Van", vehicle_type="van", manufacturer="Ford", model="Transit", capacity=Decimal("1500")),
        _vehicle(db, company, f"TX-{random.randint(1000, 9999)}", "Isuzu NPR", vehicle_type="box_truck", manufacturer="Isuzu", model="NPR", status="under_maintenance", insurance_expiry=date.today() + timedelta(days=12)),
        _vehicle(db, company, f"TX-{random.randint(1000, 9999)}", "Kenworth T680", manufacturer="Kenworth", model="T680", capacity=Decimal("12000")),
    ]
    drivers = [
        _driver(db, company, "Drew Driver", f"CDL-{random.randint(10000, 99999)}", user=driver_user),
        _driver(db, company, "Maria Santos", f"CDL-{random.randint(10000, 99999)}"),
        _driver(db, company, "Jamal Carter", f"CDL-{random.randint(10000, 99999)}"),
        _driver(db, company, "Priya Nair", f"CDL-{random.randint(10000, 99999)}", status="off_duty"),
    ]
    customers = [
        _customer(db, company, "CUS-0001", "Northwind Retail", user=customer_user),
        _customer(db, company, "CUS-0002", "Contoso Foods"),
        _customer(db, company, "CUS-0003", "Fabrikam Parts"),
    ]

    vendor = MaintenanceVendor(company_id=company.id, name="Speedy Garage", phone="+1-555-0101")
    db.add(vendor)
    db.flush()

    delivered_shipments = [_shipment(db, company, customers[0], f"SHP-{1000 + i}", status="delivered", created_days_ago=10 + i) for i in range(3)]
    active_shipments = [_shipment(db, company, customers[1], f"SHP-{2000 + i}", status="assigned", created_days_ago=2 + i) for i in range(2)]
    for i in range(3):
        _shipment(db, company, customers[2], f"SHP-{3000 + i}", status="confirmed", created_days_ago=1 + i)
    _shipment(db, company, customers[0], "SHP-4000", status="draft", created_days_ago=1)

    completed_trip = _trip(db, company, "TRP-0001", vehicles[0], drivers[1], delivered_shipments, status="completed", days_ago=8)
    active_trip = _trip(db, company, "TRP-0002", vehicles[1], drivers[0], active_shipments, status="in_progress", days_ago=1)
    _trip(db, company, "TRP-0003", vehicles[2], drivers[2], [], status="scheduled", days_ago=0)

    vehicles[1].status = "on_trip"
    drivers[0].status = "on_trip"

    for shipment in delivered_shipments:
        db.add(DeliveryProof(
            company_id=company.id, shipment_id=shipment.id, trip_id=completed_trip.id,
            receiver_name="Receiving Manager", receiver_phone="+1-555-0142",
            delivered_at=_now() - timedelta(days=1), notes="Signed at dock 4",
            latitude=32.7767, longitude=-96.7970,
        ))

    db.add(MaintenanceRecord(
        company_id=company.id, vehicle_id=vehicles[3].id, vendor_id=vendor.id,
        service_type="Brake inspection", service_date=date.today() - timedelta(days=3),
        odometer=Decimal("45100"), description="Rear brake pads replaced",
        parts_cost=Decimal("220"), labor_cost=Decimal("120"), total_cost=Decimal("340"),
        status="in_progress", next_service_date=date.today() + timedelta(days=25),
        next_service_odometer=Decimal("50000"),
    ))
    db.add(MaintenanceRecord(
        company_id=company.id, vehicle_id=vehicles[0].id, vendor_id=vendor.id,
        service_type="Oil change", service_date=date.today() - timedelta(days=20),
        odometer=Decimal("44000"), parts_cost=Decimal("80"), labor_cost=Decimal("40"),
        total_cost=Decimal("120"), status="completed",
        next_service_date=date.today() + timedelta(days=5), next_service_odometer=Decimal("49000"),
    ))

    for i, vehicle in enumerate(vehicles[:3]):
        db.add(FuelRecord(
            company_id=company.id, vehicle_id=vehicle.id, driver_id=drivers[i].id,
            fuel_type="diesel", quantity=Decimal("60"), unit_price=Decimal("3.85"),
            total_cost=Decimal("231.00"), odometer=Decimal("44000") + Decimal(500 * i),
            station_name="Love's Travel Stop", filled_at=_now() - timedelta(days=i * 4),
        ))

    for category, amount, status in [
        ("tolls", "45.50", "approved"), ("parking", "18.00", "approved"),
        ("driver_allowance", "120.00", "pending"), ("insurance", "950.00", "approved"),
        ("fuel", "231.00", "approved"),
    ]:
        db.add(Expense(
            company_id=company.id, vehicle_id=vehicles[0].id, category=category,
            amount=Decimal(amount), incurred_on=date.today() - timedelta(days=random.randint(0, 20)),
            description=f"Seeded {category}", status=status,
            approved_at=_now() if status == "approved" else None,
        ))

    db.add(Geofence(
        company_id=company.id, name="Austin Depot", shape="circle",
        center_latitude=30.2672, center_longitude=-97.7431, radius_m=1500, is_active=True,
    ))

    device = GpsDevice(
        company_id=company.id, vehicle_id=vehicles[1].id, serial_number=f"FF-DEMO-{random.randint(1000, 9999)}",
        provider="fleetflow_http", label="Demo tracker", status="active",
        secret_hash="0" * 64, installed_at=_now() - timedelta(days=30), last_seen_at=_now(),
    )
    db.add(device)
    db.flush()
    base_lat, base_lng = 30.2672, -97.7431
    for i in range(14):
        lat = base_lat + i * 0.02
        lng = base_lng - i * 0.015
        db.add(GpsLocation(
            company_id=company.id, device_id=device.id, vehicle_id=vehicles[1].id,
            driver_id=drivers[0].id, trip_id=active_trip.id,
            latitude=lat, longitude=lng, location=f"SRID=4326;POINT({lng} {lat})",
            speed_kmh=55 + random.random() * 15, heading=310, accuracy_m=6,
            ignition=True, source="simulator",
            recorded_at=_now() - timedelta(minutes=(14 - i) * 10),
            received_at=_now() - timedelta(minutes=(14 - i) * 10),
            idempotency_key=f"seed-{company.slug}-{i}",
        ))

    _notification(db, company, admin, "shipment_delivered", "3 shipments delivered", "Completed trip TRP-0001")
    _notification(db, company, dispatcher, "maintenance_due", "Brake inspection in progress", "Vehicle needs attention")
    _notification(db, company, driver_user, "trip_assigned", "Trip TRP-0002 assigned to you", "Austin hub → Dallas hub")
    db.commit()
    return company


def seed(reset: bool = False) -> None:
    with SessionLocal() as db:
        _ensure_rbac(db)
        existing = db.execute(select(Company).where(Company.slug.in_(DEMO_SLUGS))).scalars().all()
        if existing and not reset:
            print("Demo data already present. Use --reset to recreate.")
            return
        if existing:
            for company in existing:
                db.delete(company)
            db.commit()
            print("Removed existing demo companies.")
        _seed_company(db, slug="acme-demo", name="Acme Logistics (Demo)", admin_email="admin@acme.demo", city="Austin")
        _seed_company(db, slug="globex-demo", name="Globex Freight (Demo)", admin_email="admin@globex.demo", city="Dallas")
        print("Seeded demo companies: acme-demo, globex-demo")
        print(f"Demo password for all seeded users: {DEMO_PASSWORD}")
        print("Users: admin@acme.demo, dispatcher@acme.demo, fleet@acme.demo, driver@acme.demo, customer@acme.demo")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed FleetFlow development data")
    parser.add_argument("--reset", action="store_true", help="delete and recreate demo companies")
    args = parser.parse_args()
    seed(reset=args.reset)
