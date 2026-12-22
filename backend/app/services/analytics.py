import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import and_, case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.context import RequestContext
from app.models.fleet import Driver, Expense, FuelRecord, MaintenanceRecord, Vehicle
from app.models.logistics import Shipment, Trip, TripShipment
from app.models.notifications import Notification
from app.models.tracking import GpsLocation
from app.repositories.fleet import (
    DriverRepository,
    ExpenseRepository,
    FuelRepository,
    MaintenanceRepository,
    VehicleRepository,
)
from app.repositories.logistics import ShipmentRepository, TripRepository
from app.services.geo import path_distance_km


def _range(date_from: date | None, date_to: date | None, default_days: int = 30) -> tuple[datetime, datetime]:
    date_to = date_to or date.today()
    date_from = date_from or (date_to - timedelta(days=default_days))
    start = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
    end = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
    return start, end


class AnalyticsService:
    def __init__(self, db: Session, ctx: RequestContext):
        self.db = db
        self.ctx = ctx
        self.company = ctx.require_company()
        self.vehicles = VehicleRepository(db, self.company.id)
        self.drivers = DriverRepository(db, self.company.id)
        self.shipments = ShipmentRepository(db, self.company.id)
        self.trips = TripRepository(db, self.company.id)
        self.fuel = FuelRepository(db, self.company.id)
        self.maintenance = MaintenanceRepository(db, self.company.id)
        self.expenses = ExpenseRepository(db, self.company.id)

    # ------------------------------------------------------------------
    # dashboard
    # ------------------------------------------------------------------
    def dashboard(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        start, end = _range(date_from, date_to)
        vehicle_counts = self.vehicles.status_counts()
        trip_counts = self.trips.counts_by_status()
        shipment_counts = self.shipments.counts_by_status()
        total_vehicles = sum(vehicle_counts.values())
        driving_vehicles = vehicle_counts.get("on_trip", 0)
        utilizable = vehicle_counts.get("available", 0) + vehicle_counts.get("assigned", 0) + driving_vehicles
        fleet_utilization = round(driving_vehicles / utilizable * 100, 2) if utilizable else 0.0

        month_start = date.today().replace(day=1)
        monthly_expenses = self._operational_spend(month_start, date.today())
        delivery = self.shipments.delivery_stats(start.date(), end.date())
        drivers_total = self.db.execute(
            select(func.count()).select_from(Driver).where(
                Driver.company_id == self.company.id, Driver.archived_at.is_(None), Driver.status != "inactive"
            )
        ).scalar_one()
        pending = sum(
            count for status, count in shipment_counts.items()
            if status not in {"delivered", "cancelled"}
        )

        kpis = {
            "total_vehicles": total_vehicles,
            "active_vehicles": vehicle_counts.get("assigned", 0) + driving_vehicles,
            "available_vehicles": vehicle_counts.get("available", 0),
            "vehicles_under_maintenance": vehicle_counts.get("under_maintenance", 0),
            "total_drivers": int(drivers_total),
            "active_trips": trip_counts.get("in_progress", 0),
            "pending_deliveries": pending,
            "completed_deliveries": delivery["delivered"],
            "monthly_expenses": monthly_expenses,
            "fleet_utilization": fleet_utilization,
        }

        return {
            "kpis": kpis,
            "shipment_trend": self._shipment_trend(start, end),
            "delivery_success_rate": delivery["success_rate"],
            "fleet_utilization_by_status": [
                {"status": status, "count": count} for status, count in sorted(vehicle_counts.items())
            ],
            "fuel_consumption": self.fuel.monthly_totals()[-6:],
            "monthly_expenses": self._expense_series()[-6:],
            "driver_performance": self.driver_performance()[:5],
            "recent_shipments": self._recent_shipments(),
            "active_trips": self._active_trips(),
            "upcoming_maintenance": [
                {
                    "id": str(r.id), "vehicle_id": str(r.vehicle_id), "service_type": r.service_type,
                    "next_service_date": r.next_service_date, "next_service_odometer": float(r.next_service_odometer) if r.next_service_odometer else None,
                }
                for r in self.maintenance.upcoming(5)
            ],
            "expiring_documents": self.vehicles.expiring_documents(30) + [
                {
                    "vehicle_id": None, "registration_number": None, "document": "driver_license",
                    "driver_id": str(d.id), "driver_name": d.full_name,
                    "expires_on": d.license_expiry.isoformat() if d.license_expiry else None,
                    "days_left": (d.license_expiry - date.today()).days if d.license_expiry else None,
                }
                for d in self.drivers.expiring_licenses(30)
            ],
            "recent_notifications": [
                {
                    "id": str(n.id), "type": n.type, "title": n.title, "body": n.body,
                    "read_at": n.read_at, "created_at": n.created_at,
                }
                for n in self.db.execute(
                    select(Notification)
                    .where(Notification.company_id == self.company.id, Notification.user_id == self.ctx.user.id)
                    .order_by(Notification.created_at.desc()).limit(5)
                ).scalars()
            ],
            "fleet_map": self._fleet_map(),
        }

    def _operational_spend(self, date_from: date, date_to: date) -> float:
        expenses = self.db.execute(
            select(func.coalesce(func.sum(Expense.amount), 0)).where(
                Expense.company_id == self.company.id,
                Expense.status == "approved",
                Expense.incurred_on >= date_from,
                Expense.incurred_on <= date_to,
                Expense.category.not_in(("fuel", "maintenance")),
            )
        ).scalar_one()
        fuel = self.db.execute(
            select(func.coalesce(func.sum(FuelRecord.total_cost), 0)).where(
                FuelRecord.company_id == self.company.id,
                func.date(FuelRecord.filled_at) >= date_from,
                func.date(FuelRecord.filled_at) <= date_to,
            )
        ).scalar_one()
        maintenance = self.maintenance.total_cost_between(date_from, date_to)
        return float(expenses) + float(fuel) + float(maintenance)

    def _expense_series(self) -> list[dict]:
        series: dict[str, float] = {}
        for row in self.expenses.monthly_totals(status=None):
            series[row["month"]] = series.get(row["month"], 0) + row["amount"]
        for row in self.fuel.monthly_totals():
            series[row["month"]] = series.get(row["month"], 0) + row["cost"]
        month = func.to_char(MaintenanceRecord.service_date, "YYYY-MM-01")
        for m, total in self.db.execute(
            select(month, func.sum(MaintenanceRecord.total_cost))
            .where(MaintenanceRecord.company_id == self.company.id)
            .group_by(month).order_by(month)
        ).all():
            series[m] = series.get(m, 0) + float(total or 0)
        return [{"month": m, "amount": round(v, 2)} for m, v in sorted(series.items())]

    def _shipment_trend(self, start: datetime, end: datetime) -> list[dict]:
        month = func.date_trunc("month", Shipment.created_at)
        rows = self.db.execute(
            select(month, func.count(), func.sum(case((Shipment.status == "delivered", 1), else_=0)))
            .where(Shipment.company_id == self.company.id, Shipment.created_at.between(start, end))
            .group_by(month).order_by(month)
        ).all()
        return [
            {"month": row[0].date().isoformat() if row[0] else None, "created": int(row[1]), "delivered": int(row[2] or 0)}
            for row in rows
        ]

    def _recent_shipments(self) -> list[dict]:
        rows = self.db.execute(
            select(Shipment).where(Shipment.company_id == self.company.id)
            .order_by(Shipment.created_at.desc()).limit(8)
        ).unique().scalars().all()
        return [
            {
                "id": str(s.id), "shipment_number": s.shipment_number, "status": s.status,
                "customer": s.customer.name if s.customer else None,
                "pickup_address": s.pickup_address, "delivery_address": s.delivery_address,
                "expected_delivery_at": s.expected_delivery_at, "priority": s.priority,
                "created_at": s.created_at,
            }
            for s in rows
        ]

    def _active_trips(self) -> list[dict]:
        rows = self.db.execute(
            self.trips.scoped().where(Trip.status == "in_progress").order_by(Trip.actual_start.desc()).limit(8)
        ).scalars().all()
        return [
            {
                "id": str(t.id), "trip_number": t.trip_number, "status": t.status,
                "vehicle": t.vehicle.registration_number if t.vehicle else None,
                "driver": t.driver.full_name if t.driver else None,
                "destination": t.destination, "actual_start": t.actual_start,
            }
            for t in rows
        ]

    def _fleet_map(self) -> list[dict]:
        latest = self.db.execute(
            select(GpsLocation)
            .where(GpsLocation.company_id == self.company.id)
            .order_by(GpsLocation.vehicle_id, GpsLocation.recorded_at.desc())
            .ext(distinct_on(GpsLocation.vehicle_id))
        ).scalars().all()
        vehicles = {v.id: v for v in self.db.execute(self.vehicles.scoped()).scalars().all()}
        return [
            {
                "vehicle_id": str(loc.vehicle_id),
                "registration_number": vehicles[loc.vehicle_id].registration_number if loc.vehicle_id in vehicles else None,
                "latitude": loc.latitude, "longitude": loc.longitude, "speed_kmh": loc.speed_kmh,
                "recorded_at": loc.recorded_at, "source": loc.source,
            }
            for loc in latest
        ]

    # ------------------------------------------------------------------
    # driver performance
    # ------------------------------------------------------------------
    def driver_performance(self, date_from: date | None = None, date_to: date | None = None) -> list[dict]:
        trip_filters = [Trip.company_id == self.company.id, Trip.status == "completed"]
        shipment_filters = [Shipment.company_id == self.company.id]
        if date_from:
            trip_filters.append(func.date(Trip.actual_completion) >= date_from)
            shipment_filters.append(func.date(Shipment.delivered_at) >= date_from)
        if date_to:
            trip_filters.append(func.date(Trip.actual_completion) <= date_to)
            shipment_filters.append(func.date(Shipment.delivered_at) <= date_to)

        trip_rows = {
            row[0]: row
            for row in self.db.execute(
                select(
                    Trip.driver_id,
                    func.count(Trip.id),
                    func.coalesce(func.sum(Trip.actual_distance_km), 0),
                ).where(*trip_filters).group_by(Trip.driver_id)
            ).all()
        }
        shipment_rows = {
            row[0]: row
            for row in self.db.execute(
                select(
                    Trip.driver_id,
                    func.sum(case((Shipment.status == "delivered", 1), else_=0)),
                    func.sum(case((Shipment.status == "failed_delivery", 1), else_=0)),
                    func.sum(case((and_(Shipment.status == "delivered", Shipment.expected_delivery_at.is_not(None), Shipment.delivered_at <= Shipment.expected_delivery_at), 1), else_=0)),
                )
                .join(TripShipment, TripShipment.shipment_id == Shipment.id)
                .join(Trip, Trip.id == TripShipment.trip_id)
                .where(*shipment_filters)
                .group_by(Trip.driver_id)
            ).all()
        }
        drivers = self.db.execute(self.drivers.scoped()).scalars().all()
        results = []
        for driver in drivers:
            trip_row = trip_rows.get(driver.id)
            ship_row = shipment_rows.get(driver.id)
            delivered = int(ship_row[1] or 0) if ship_row else 0
            failed = int(ship_row[2] or 0) if ship_row else 0
            on_time = int(ship_row[3] or 0) if ship_row else 0
            attempts = delivered + failed
            results.append(
                {
                    "driver_id": str(driver.id),
                    "full_name": driver.full_name,
                    "trips_completed": int(trip_row[1]) if trip_row else 0,
                    "deliveries_completed": delivered,
                    "deliveries_failed": failed,
                    "distance_covered_km": round(float(trip_row[2] or 0), 2) if trip_row else 0.0,
                    "on_time_rate": round(on_time / delivered * 100, 2) if delivered else 0.0,
                    "success_rate": round(delivered / attempts * 100, 2) if attempts else 0.0,
                }
            )
        return sorted(results, key=lambda r: (r["deliveries_completed"], r["trips_completed"]), reverse=True)

    # ------------------------------------------------------------------
    # reports
    # ------------------------------------------------------------------
    def fleet_report(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        start, end = _range(date_from, date_to, 90)
        rows = []
        for vehicle in self.db.execute(self.vehicles.scoped()).scalars().all():
            trips = self.db.execute(
                select(func.count(Trip.id), func.coalesce(func.sum(Trip.actual_distance_km), 0))
                .where(Trip.company_id == self.company.id, Trip.vehicle_id == vehicle.id, Trip.status == "completed",
                       Trip.actual_completion.between(start, end))
            ).one()
            maintenance = self.db.execute(
                select(func.coalesce(func.sum(MaintenanceRecord.total_cost), 0), func.count())
                .where(MaintenanceRecord.company_id == self.company.id, MaintenanceRecord.vehicle_id == vehicle.id,
                       MaintenanceRecord.service_date.between(start.date(), end.date()))
            ).one()
            rows.append(
                {
                    "vehicle_id": str(vehicle.id),
                    "registration_number": vehicle.registration_number,
                    "name": vehicle.name,
                    "status": vehicle.status,
                    "trips_completed": int(trips[0]),
                    "distance_km": round(float(trips[1] or 0), 2),
                    "maintenance_cost": float(maintenance[0] or 0),
                    "maintenance_events": int(maintenance[1]),
                    "odometer": float(vehicle.current_odometer),
                }
            )
        summary = {
            "vehicles": len(rows),
            "trips_completed": sum(r["trips_completed"] for r in rows),
            "distance_km": round(sum(r["distance_km"] for r in rows), 2),
            "maintenance_cost": round(sum(r["maintenance_cost"] for r in rows), 2),
        }
        return {"report": "fleet_utilization", "date_from": start.date(), "date_to": end.date(), "summary": summary, "rows": rows}

    def delivery_report(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        start, end = _range(date_from, date_to, 90)
        shipments = self.db.execute(
            select(Shipment).where(Shipment.company_id == self.company.id, Shipment.created_at.between(start, end))
            .order_by(Shipment.created_at.desc())
        ).unique().scalars().all()
        rows = []
        durations = []
        on_time = 0
        for s in shipments:
            duration_hours = None
            if s.delivered_at and s.created_at:
                durations.append((s.delivered_at - s.created_at).total_seconds() / 3600)
                duration_hours = round(durations[-1], 2)
                if s.expected_delivery_at and s.delivered_at <= s.expected_delivery_at:
                    on_time += 1
            rows.append(
                {
                    "shipment_number": s.shipment_number, "customer": s.customer.name if s.customer else None,
                    "status": s.status, "priority": s.priority, "created_at": s.created_at,
                    "delivered_at": s.delivered_at, "expected_delivery_at": s.expected_delivery_at,
                    "duration_hours": duration_hours,
                }
            )
        delivered = sum(1 for s in shipments if s.status == "delivered")
        failed = sum(1 for s in shipments if s.status == "failed_delivery")
        summary = {
            "shipments": len(shipments),
            "delivered": delivered,
            "failed": failed,
            "success_rate": round(delivered / (delivered + failed) * 100, 2) if delivered + failed else 0,
            "on_time_percentage": round(on_time / delivered * 100, 2) if delivered else 0,
            "average_delivery_duration_hours": round(sum(durations) / len(durations), 2) if durations else 0,
        }
        return {"report": "deliveries", "date_from": start.date(), "date_to": end.date(), "summary": summary, "rows": rows}

    def expense_report(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        start, end = _range(date_from, date_to, 90)
        expenses = self.db.execute(
            select(Expense).where(Expense.company_id == self.company.id, Expense.incurred_on.between(start.date(), end.date()))
            .order_by(Expense.incurred_on.desc())
        ).scalars().all()
        fuel_total = self.db.execute(
            select(func.coalesce(func.sum(FuelRecord.total_cost), 0)).where(
                FuelRecord.company_id == self.company.id, func.date(FuelRecord.filled_at).between(start.date(), end.date())
            )
        ).scalar_one()
        maintenance_total = self.maintenance.total_cost_between(start.date(), end.date())
        distance = self.db.execute(
            select(func.coalesce(func.sum(Trip.actual_distance_km), 0)).where(
                Trip.company_id == self.company.id, Trip.status == "completed", Trip.actual_completion.between(start, end)
            )
        ).scalar_one()
        expense_total = float(sum((e.amount for e in expenses), Decimal(0)))
        total = expense_total + float(fuel_total) + float(maintenance_total)
        rows = [
            {
                "kind": "expense", "date": e.incurred_on.isoformat(), "category": e.category,
                "amount": float(e.amount), "status": e.status, "description": e.description,
            }
            for e in expenses
        ]
        rows += [
            {"kind": "maintenance", "date": m.service_date.isoformat(), "category": "maintenance", "amount": float(m.total_cost), "status": "recorded", "description": m.service_type}
            for m in self.db.execute(select(MaintenanceRecord).where(MaintenanceRecord.company_id == self.company.id, MaintenanceRecord.service_date.between(start.date(), end.date()))).scalars()
        ]
        rows.sort(key=lambda r: r["date"], reverse=True)
        summary = {
            "expenses": round(expense_total, 2),
            "fuel": round(float(fuel_total), 2),
            "maintenance": round(float(maintenance_total), 2),
            "total_operating": round(total, 2),
            "distance_km": round(float(distance), 2),
            "cost_per_km": round(total / float(distance), 2) if distance else None,
        }
        return {"report": "expenses", "date_from": start.date(), "date_to": end.date(), "summary": summary, "rows": rows}

    def driver_report(self, date_from: date | None = None, date_to: date | None = None) -> dict:
        rows = self.driver_performance(date_from, date_to)
        return {
            "report": "driver_performance", "date_from": date_from, "date_to": date_to,
            "summary": {
                "drivers": len(rows),
                "total_deliveries": sum(r["deliveries_completed"] for r in rows),
                "avg_success_rate": round(sum(r["success_rate"] for r in rows) / len(rows), 2) if rows else 0,
            },
            "rows": rows,
        }
