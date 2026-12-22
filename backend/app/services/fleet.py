from __future__ import annotations

import uuid
from datetime import date

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.core.exceptions import ConflictError, NotFoundError
from app.core.files import save_upload
from app.core.pagination import PageParams
from app.models.fleet import Driver, DriverDocument, Vehicle, VehicleDocument
from app.models.logistics import Trip
from app.repositories.fleet import (
    DriverDocumentRepository,
    DriverRepository,
    VehicleDocumentRepository,
    VehicleRepository,
)
from app.schemas.fleet import DriverCreate, DriverUpdate, VehicleCreate, VehicleUpdate
from app.services.audit import record_audit, snapshot
from app.services.common import utcnow


class VehicleService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = VehicleRepository(db, self.company.id)
        self.documents = VehicleDocumentRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None, status=None, vehicle_type=None, sort=None, order="desc"):
        filters = {"status": status, "vehicle_type": vehicle_type}
        return self.repo.paginate(params, search=search, sort=sort, order=order, filters=filters, include_archived=False)

    def get(self, vehicle_id: uuid.UUID) -> Vehicle:
        return self.repo.require(vehicle_id, include_archived=False)

    def create(self, data: VehicleCreate) -> Vehicle:
        if self.repo.by_registration(data.registration_number):
            raise ConflictError("A vehicle with this registration number already exists")
        vehicle = Vehicle(company_id=self.company.id, **data.model_dump())
        self.repo.add(vehicle)
        record_audit(self.db, self.ctx, action="vehicle.create", entity_type="vehicle", entity_id=vehicle.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(vehicle)
        return vehicle

    def update(self, vehicle_id: uuid.UUID, data: VehicleUpdate) -> Vehicle:
        vehicle = self.repo.require(vehicle_id)
        if vehicle.archived_at is not None:
            raise ConflictError("Archived vehicles cannot be edited")
        changes = data.model_dump(exclude_unset=True)
        if "registration_number" in changes and changes["registration_number"] != vehicle.registration_number:
            if self.repo.by_registration(changes["registration_number"]):
                raise ConflictError("A vehicle with this registration number already exists")
        before = snapshot(vehicle, list(changes.keys()))
        for field, value in changes.items():
            setattr(vehicle, field, value)
        record_audit(
            self.db, self.ctx, action="vehicle.update", entity_type="vehicle", entity_id=vehicle.id,
            before=before, after={k: str(v) if isinstance(v, uuid.UUID) else v for k, v in changes.items()},
        )
        self.db.commit()
        self.db.refresh(vehicle)
        return vehicle

    def archive(self, vehicle_id: uuid.UUID) -> Vehicle:
        vehicle = self.repo.require(vehicle_id)
        active_trip = self.db.query(Trip).filter(
            Trip.company_id == self.company.id,
            Trip.vehicle_id == vehicle_id,
            Trip.status.in_(("scheduled", "in_progress")),
        ).first()
        if active_trip:
            raise ConflictError("Vehicle has an active trip and cannot be archived")
        vehicle.archived_at = utcnow()
        vehicle.status = "inactive"
        record_audit(self.db, self.ctx, action="vehicle.archive", entity_type="vehicle", entity_id=vehicle.id)
        self.db.commit()
        self.db.refresh(vehicle)
        return vehicle

    # ---------- documents ----------
    def list_documents(self, vehicle_id: uuid.UUID) -> list[VehicleDocument]:
        self.repo.require(vehicle_id)
        return list(
            self.db.query(VehicleDocument)
            .filter(VehicleDocument.company_id == self.company.id, VehicleDocument.vehicle_id == vehicle_id)
            .order_by(VehicleDocument.created_at.desc())
            .all()
        )

    def upload_document(self, vehicle_id: uuid.UUID, *, document_type: str, expires_at: date | None, file: UploadFile) -> VehicleDocument:
        self.repo.require(vehicle_id)
        stored = save_upload(file.file, file.filename or "document", file.content_type, company_id=self.company.id, category="vehicle-documents")
        document = VehicleDocument(
            company_id=self.company.id,
            vehicle_id=vehicle_id,
            document_type=document_type,
            file_name=stored.original_name,
            file_path=stored.path,
            mime_type=stored.mime_type,
            size_bytes=stored.size,
            expires_at=expires_at,
            uploaded_by=self.ctx.user.id,
        )
        self.db.add(document)
        record_audit(self.db, self.ctx, action="vehicle.document.upload", entity_type="vehicle_document", entity_id=document.id, after={"vehicle_id": str(vehicle_id), "document_type": document_type})
        self.db.commit()
        self.db.refresh(document)
        return document

    def get_document(self, document_id: uuid.UUID) -> VehicleDocument:
        document = self.documents.get(document_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document

    def delete_document(self, document_id: uuid.UUID) -> None:
        document = self.get_document(document_id)
        self.db.delete(document)
        record_audit(self.db, self.ctx, action="vehicle.document.delete", entity_type="vehicle_document", entity_id=document_id)
        self.db.commit()

    def expiring_documents(self, within_days: int = 30) -> list[dict]:
        return self.repo.expiring_documents(within_days)

    def history(self, vehicle_id: uuid.UUID) -> dict:
        from app.models.fleet import MaintenanceRecord

        vehicle = self.repo.require(vehicle_id)
        trips = self.db.query(Trip).filter(Trip.company_id == self.company.id, Trip.vehicle_id == vehicle.id).order_by(Trip.created_at.desc()).limit(50).all()
        maintenance = self.db.query(MaintenanceRecord).filter(
            MaintenanceRecord.company_id == self.company.id, MaintenanceRecord.vehicle_id == vehicle.id
        ).order_by(MaintenanceRecord.service_date.desc()).limit(50).all()
        return {
            "vehicle": vehicle,
            "trips": [
                {"id": t.id, "trip_number": t.trip_number, "status": t.status, "destination": t.destination, "actual_start": t.actual_start, "actual_completion": t.actual_completion, "created_at": t.created_at}
                for t in trips
            ],
            "maintenance": [
                {"id": m.id, "service_type": m.service_type, "service_date": m.service_date, "odometer": m.odometer, "total_cost": m.total_cost, "status": m.status}
                for m in maintenance
            ],
            "documents": [
                {"id": d.id, "document_type": d.document_type, "file_name": d.file_name, "expires_at": d.expires_at, "created_at": d.created_at}
                for d in self.list_documents(vehicle.id)
            ],
        }


class DriverService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.repo = DriverRepository(db, self.company.id)
        self.documents = DriverDocumentRepository(db, self.company.id)

    def list(self, params: PageParams, *, search=None, status=None, sort=None, order="desc"):
        return self.repo.paginate(params, search=search, sort=sort, order=order, filters={"status": status})

    def get(self, driver_id: uuid.UUID) -> Driver:
        return self.repo.require(driver_id, include_archived=False)

    def create(self, data: DriverCreate) -> Driver:
        existing = self.repo.find_one(license_number=data.license_number)
        if existing:
            raise ConflictError("A driver with this license number already exists")
        driver = Driver(company_id=self.company.id, **data.model_dump())
        self.repo.add(driver)
        record_audit(self.db, self.ctx, action="driver.create", entity_type="driver", entity_id=driver.id, after=data.model_dump(mode="json"))
        self.db.commit()
        self.db.refresh(driver)
        return driver

    def update(self, driver_id: uuid.UUID, data: DriverUpdate) -> Driver:
        driver = self.repo.require(driver_id)
        changes = data.model_dump(exclude_unset=True)
        before = snapshot(driver, list(changes.keys()))
        for field, value in changes.items():
            setattr(driver, field, value)
        record_audit(self.db, self.ctx, action="driver.update", entity_type="driver", entity_id=driver.id, before=before, after=data.model_dump(exclude_unset=True, mode="json"))
        self.db.commit()
        self.db.refresh(driver)
        return driver

    def archive(self, driver_id: uuid.UUID) -> Driver:
        driver = self.repo.require(driver_id)
        active_trip = self.db.query(Trip).filter(
            Trip.company_id == self.company.id, Trip.driver_id == driver_id, Trip.status.in_(("scheduled", "in_progress"))
        ).first()
        if active_trip:
            raise ConflictError("Driver has an active trip and cannot be archived")
        driver.archived_at = utcnow()
        driver.status = "inactive"
        record_audit(self.db, self.ctx, action="driver.archive", entity_type="driver", entity_id=driver.id)
        self.db.commit()
        self.db.refresh(driver)
        return driver

    def list_documents(self, driver_id: uuid.UUID) -> list[DriverDocument]:
        self.repo.require(driver_id)
        return list(
            self.db.query(DriverDocument)
            .filter(DriverDocument.company_id == self.company.id, DriverDocument.driver_id == driver_id)
            .order_by(DriverDocument.created_at.desc())
            .all()
        )

    def upload_document(self, driver_id: uuid.UUID, *, document_type: str, expires_at: date | None, file: UploadFile) -> DriverDocument:
        self.repo.require(driver_id)
        stored = save_upload(file.file, file.filename or "document", file.content_type, company_id=self.company.id, category="driver-documents")
        document = DriverDocument(
            company_id=self.company.id,
            driver_id=driver_id,
            document_type=document_type,
            file_name=stored.original_name,
            file_path=stored.path,
            mime_type=stored.mime_type,
            size_bytes=stored.size,
            expires_at=expires_at,
            uploaded_by=self.ctx.user.id,
        )
        self.db.add(document)
        record_audit(self.db, self.ctx, action="driver.document.upload", entity_type="driver_document", entity_id=document.id, after={"driver_id": str(driver_id)})
        self.db.commit()
        self.db.refresh(document)
        return document

    def get_document(self, document_id: uuid.UUID) -> DriverDocument:
        document = self.documents.get(document_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document

    def delete_document(self, document_id: uuid.UUID) -> None:
        document = self.get_document(document_id)
        self.db.delete(document)
        self.db.commit()

    def history(self, driver_id: uuid.UUID) -> dict:
        driver = self.repo.require(driver_id)
        trips = self.db.query(Trip).filter(Trip.company_id == self.company.id, Trip.driver_id == driver.id).order_by(Trip.created_at.desc()).limit(50).all()
        return {
            "driver": driver,
            "trips": [
                {"id": t.id, "trip_number": t.trip_number, "status": t.status, "destination": t.destination, "actual_start": t.actual_start, "actual_completion": t.actual_completion, "distance_km": float(t.actual_distance_km) if t.actual_distance_km else None}
                for t in trips
            ],
            "documents": [
                {"id": d.id, "document_type": d.document_type, "file_name": d.file_name, "expires_at": d.expires_at, "created_at": d.created_at}
                for d in self.list_documents(driver.id)
            ],
        }
