import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, OnDestroy, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { TripDetail, TripStop } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { MapComponent } from '../../shared/map';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';
import { MapMarker } from '../../core/map-provider';

@Component({
  selector: 'app-trip-detail-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DatePipe, CurrencyPipe, MapComponent, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  templateUrl: './trip-detail-page.html',
})
export class TripDetailPageComponent implements OnInit, OnDestroy {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('assignDialog') assignTemplate!: TemplateRef<unknown>;
  @ViewChild('completeDialog') completeTemplate!: TemplateRef<unknown>;

  readonly id = this.route.snapshot.paramMap.get('id')!;
  readonly detail = signal<TripDetail | null>(null);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly sharing = signal(false);
  readonly lastSharedAt = signal<string | null>(null);
  readonly shareError = signal<string | null>(null);
  private watchId: number | null = null;

  readonly assignForm = this.fb.nonNullable.group({ vehicle_id: [''], driver_id: [''] });
  readonly completeForm = this.fb.nonNullable.group({ actual_distance_km: [0], notes: [''] });

  ngOnInit(): void {
    this.refs.load();
    this.load();
  }

  ngOnDestroy(): void {
    this.stopSharing();
  }

  canShareLocation(): boolean {
    return this.auth.can('tracking:ingest');
  }

  toggleSharing(): void {
    if (this.sharing()) {
      this.stopSharing();
      return;
    }
    if (!('geolocation' in navigator)) {
      this.shareError.set('Geolocation is not supported by this browser.');
      return;
    }
    this.shareError.set(null);
    this.watchId = navigator.geolocation.watchPosition(
      (position) => this.sendLocation(position),
      (error) => {
        this.shareError.set(error.message);
        this.stopSharing();
      },
      { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 },
    );
    this.sharing.set(true);
  }

  private sendLocation(position: GeolocationPosition): void {
    const speed = position.coords.speed != null && Number.isFinite(position.coords.speed) ? Math.max(0, position.coords.speed * 3.6) : null;
    const heading = position.coords.heading != null && Number.isFinite(position.coords.heading) ? position.coords.heading : null;
    this.api
      .post('/tracking/driver-location', {
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        recorded_at: new Date(position.timestamp).toISOString(),
        speed_kmh: speed,
        heading,
        accuracy_m: position.coords.accuracy,
        trip_id: this.id,
        consent: true,
      })
      .subscribe({
        next: () => this.lastSharedAt.set(new Date().toLocaleTimeString()),
        error: (error) => this.shareError.set(error?.error?.error?.message ?? 'Could not send location'),
      });
  }

  stopSharing(): void {
    if (this.watchId !== null) {
      navigator.geolocation.clearWatch(this.watchId);
      this.watchId = null;
    }
    this.sharing.set(false);
  }

  load(): void {
    this.loading.set(true);
    this.api.get<TripDetail>(`/trips/${this.id}`).subscribe({
      next: (detail) => {
        this.detail.set(detail);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load trip');
      },
    });
  }

  canOperate(): boolean {
    return this.auth.can('trips:dispatch') || this.auth.can('trips:read_own');
  }

  markers(): MapMarker[] {
    return (this.detail()?.stops ?? [])
      .filter((stop) => stop.latitude != null && stop.longitude != null)
      .map((stop) => ({
        lat: stop.latitude as number,
        lng: stop.longitude as number,
        color: stop.kind === 'pickup' ? '#10b981' : '#2563eb',
        popup: `${stop.sequence}. ${stop.kind} · ${stop.address}`,
      }));
  }

  routePoints(): { lat: number; lng: number }[] {
    return this.markers().map((m) => ({ lat: m.lat, lng: m.lng }));
  }

  openAssign(): void {
    const trip = this.detail();
    this.assignForm.reset({ vehicle_id: trip?.vehicle_id ?? '', driver_id: trip?.driver_id ?? '' });
    this.dialog.open(this.assignTemplate, { width: '520px' });
  }

  assign(): void {
    this.saving.set(true);
    const value = this.assignForm.getRawValue();
    this.api
      .post(`/trips/${this.id}/assign`, {
        vehicle_id: value.vehicle_id || null,
        driver_id: value.driver_id || null,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.dialog.closeAll();
          this.toast.success('Trip dispatched');
          this.load();
          this.refs.load(true);
        },
        error: (error) => {
          this.saving.set(false);
          this.toast.apiError(error, 'Could not assign trip');
        },
      });
  }

  start(): void {
    this.api.post(`/trips/${this.id}/start`).subscribe({
      next: () => {
        this.toast.success('Trip started');
        this.load();
      },
      error: (error) => this.toast.apiError(error, 'Could not start trip'),
    });
  }

  openComplete(): void {
    this.completeForm.reset({ actual_distance_km: Number(this.detail()?.actual_distance_km ?? 0), notes: '' });
    this.dialog.open(this.completeTemplate, { width: '480px' });
  }

  complete(): void {
    this.saving.set(true);
    this.api.post(`/trips/${this.id}/complete`, this.completeForm.getRawValue()).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Trip completed');
        this.load();
        this.refs.load(true);
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not complete trip');
      },
    });
  }

  cancel(): void {
    this.confirm.confirm({ title: 'Cancel trip', message: 'Cancel this trip? Shipments will be unassigned.', confirmLabel: 'Cancel trip', danger: true }).subscribe((ok) => {
      if (!ok) return;
      this.api.post(`/trips/${this.id}/cancel`, {}).subscribe({
        next: () => {
          this.toast.success('Trip cancelled');
          this.load();
          this.refs.load(true);
        },
        error: (error) => this.toast.apiError(error),
      });
    });
  }

  updateStop(stop: TripStop, status: string): void {
    this.api.patch(`/trips/${this.id}/stops/${stop.id}`, { status }).subscribe({
      next: () => this.load(),
      error: (error) => this.toast.apiError(error),
    });
  }

  updateShipment(shipmentId: string, status: string): void {
    this.api.post(`/trips/${this.id}/shipments/${shipmentId}/status`, { status }).subscribe({
      next: () => {
        this.toast.success(`Shipment marked ${status.replaceAll('_', ' ')}`);
        this.load();
      },
      error: (error) => this.toast.apiError(error),
    });
  }

  shipmentActions(status: string): { label: string; status: string }[] {
    switch (status) {
      case 'picked_up':
        return [{ label: 'In transit', status: 'in_transit' }, { label: 'Failed', status: 'failed_delivery' }];
      case 'in_transit':
        return [{ label: 'Out for delivery', status: 'out_for_delivery' }, { label: 'Failed', status: 'failed_delivery' }];
      case 'out_for_delivery':
        return [{ label: 'Failed', status: 'failed_delivery' }];
      default:
        return [];
    }
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
