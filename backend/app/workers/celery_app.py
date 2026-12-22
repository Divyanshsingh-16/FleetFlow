from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery("fleetflow", broker=settings.celery_broker_url, backend=settings.celery_result_backend)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "document-expiry-alerts": {"task": "app.workers.tasks.check_document_expiry", "schedule": crontab(hour=7, minute=0)},
        "maintenance-due-alerts": {"task": "app.workers.tasks.check_maintenance_due", "schedule": crontab(hour=7, minute=15)},
        "gps-device-offline-alerts": {"task": "app.workers.tasks.check_offline_devices", "schedule": 300.0},
        "purge-old-gps-locations": {"task": "app.workers.tasks.purge_gps_locations", "schedule": crontab(hour=2, minute=30)},
    },
)
celery_app.autodiscover_tasks(["app.workers"])
