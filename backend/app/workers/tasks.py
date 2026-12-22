from __future__ import annotations

import logging
from datetime import UTC, date, datetime, timedelta

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.fleet import Driver, Vehicle
from app.models.tenancy import Company
from app.models.tracking import GpsDevice, GpsLocation
from app.services.notification import notify_permission
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.check_document_expiry")
def check_document_expiry() -> dict:
    from sqlalchemy import select

    created = 0
    with SessionLocal() as db:
        for company in db.execute(select(Company).where(Company.status == "active")).scalars():
            limit = date.today() + timedelta(days=30)
            vehicles = db.execute(
                select(Vehicle).where(Vehicle.company_id == company.id, Vehicle.archived_at.is_(None))
            ).scalars().all()
            for vehicle in vehicles:
                for label in ("insurance_expiry", "fitness_expiry", "permit_expiry", "pollution_expiry"):
                    expiry = getattr(vehicle, label)
                    if expiry and expiry <= limit:
                        created += len(notify_permission(
                            db, company_id=company.id, permission="vehicles:read",
                            type="document_expiring",
                            title=f"{vehicle.registration_number} {label.replace('_expiry', '').replace('_', ' ')} expires {expiry}",
                            body="Renew the document to keep the vehicle compliant.",
                            data={"vehicle_id": str(vehicle.id), "document": label},
                        ))
            drivers = db.execute(select(Driver).where(Driver.company_id == company.id, Driver.archived_at.is_(None))).scalars().all()
            for driver in drivers:
                if driver.license_expiry and driver.license_expiry <= limit:
                    created += len(notify_permission(
                        db, company_id=company.id, permission="drivers:read",
                        type="document_expiring",
                        title=f"Driver license for {driver.full_name} expires {driver.license_expiry}",
                        data={"driver_id": str(driver.id)},
                    ))
        db.commit()
    return {"notifications_created": created}


@celery_app.task(name="app.workers.tasks.check_maintenance_due")
def check_maintenance_due() -> dict:
    from sqlalchemy import select

    from app.models.fleet import MaintenanceRecord

    created = 0
    with SessionLocal() as db:
        limit = date.today() + timedelta(days=7)
        records = db.execute(
            select(MaintenanceRecord).where(
                MaintenanceRecord.next_service_date.is_not(None),
                MaintenanceRecord.next_service_date <= limit,
                MaintenanceRecord.status != "cancelled",
            )
        ).scalars().all()
        for record in records:
            created += len(notify_permission(
                db, company_id=record.company_id, permission="maintenance:read",
                type="maintenance_due",
                title=f"Maintenance due for vehicle on {record.next_service_date}",
                body=record.service_type,
                data={"vehicle_id": str(record.vehicle_id), "maintenance_id": str(record.id)},
            ))
        db.commit()
    return {"notifications_created": created}


@celery_app.task(name="app.workers.tasks.check_offline_devices")
def check_offline_devices() -> dict:
    from sqlalchemy import select

    threshold = datetime.now(UTC) - timedelta(seconds=settings.gps_offline_threshold_seconds)
    updated = 0
    with SessionLocal() as db:
        devices = db.execute(
            select(GpsDevice).where(GpsDevice.status == "active", GpsDevice.last_seen_at.is_not(None), GpsDevice.last_seen_at < threshold)
        ).scalars().all()
        for device in devices:
            device.status = "offline"
            notify_permission(
                db, company_id=device.company_id, permission="tracking:read",
                type="device_offline",
                title=f"GPS device {device.serial_number} is offline",
                body="No heartbeat received within the configured threshold.",
                data={"device_id": str(device.id), "vehicle_id": str(device.vehicle_id)},
            )
            updated += 1
        db.commit()
    return {"devices_marked_offline": updated}


@celery_app.task(name="app.workers.tasks.purge_gps_locations")
def purge_gps_locations() -> dict:
    cutoff = datetime.now(UTC) - timedelta(days=settings.gps_retention_days)
    with SessionLocal() as db:
        deleted = db.query(GpsLocation).filter(GpsLocation.recorded_at < cutoff).delete(synchronize_session=False)
        db.commit()
    return {"deleted": deleted, "retention_days": settings.gps_retention_days}
