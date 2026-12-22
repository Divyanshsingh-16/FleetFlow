import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { Subscription } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { Geofence, GpsDevice, LiveVehicle, LocationPoint, Page } from '../../core/models';
import { RealtimeService } from '../../core/realtime.service';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { MapComponent } from '../../shared/map';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';
import { EmptyStateComponent } from '../../shared/empty-state';
import { MapMarker } from '../../core/map-provider';

type Tab = 'live' | 'devices' | 'geofences';

@Component({
  selector: 'app-tracking-page',
  imports: [ReactiveFormsModule, FormsModule, DatePipe, DecimalPipe, MapComponent, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  templateUrl: './tracking-page.html',
})
export class TrackingPageComponent implements OnInit, OnDestroy {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly fb = inject(FormBuilder);
  private readonly realtime = inject(RealtimeService);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  readonly tab = signal<Tab>('live');
  readonly live = signal<LiveVehicle[]>([]);
  readonly selectedVehicle = signal<string | null>(null);
  readonly history = signal<LocationPoint[]>([]);
  readonly historyFrom = signal(this.defaultFrom());
  readonly historyTo = signal('');
  readonly devices = signal<GpsDevice[]>([]);
  readonly geofences = signal<Geofence[]>([]);
  readonly geofenceEvents = signal<Record<string, unknown>[]>([]);
  readonly createdDevice = signal<{ serial: string; secret: string } | null>(null);
  readonly simulatorStatus = signal<{ running: boolean; sessions?: { simulator_id: string; vehicle_id: string; points_sent: number }[] }>({ running: false });
  readonly loading = signal(false);

  readonly deviceForm = this.fb.nonNullable.group({
    vehicle_id: ['', Validators.required],
    label: [''],
    provider: ['fleetflow_http'],
  });
  readonly geofenceForm = this.fb.nonNullable.group({
    name: ['', Validators.required],
    center_latitude: [12.9716, Validators.required],
    center_longitude: [77.5946, Validators.required],
    radius_m: [1000, [Validators.required, Validators.min(50)]],
    alert_on_enter: [true],
    alert_on_exit: [true],
  });
  readonly simulatorForm = this.fb.nonNullable.group({
    vehicle_id: ['', Validators.required],
    speed_kmh: [45, [Validators.required, Validators.min(1), Validators.max(160)]],
    duration_seconds: [300, [Validators.required, Validators.min(10)]],
  });

  private subscriptions: Subscription[] = [];

  ngOnInit(): void {
    this.refs.load();
    this.loadLive();
    this.realtime.connect();
    this.subscriptions.push(
      this.realtime.locations$.subscribe((location) => {
        this.live.update((rows) =>
          rows.map((row) =>
            row.vehicle_id === location.vehicle_id
              ? { ...row, latitude: location.latitude, longitude: location.longitude, speed_kmh: location.speed_kmh ?? row.speed_kmh, source: location.source, online: true, last_seen_at: location.recorded_at }
              : row,
          ),
        );
        if (this.selectedVehicle() === location.vehicle_id) {
          const point: LocationPoint = {
            id: crypto.randomUUID(), vehicle_id: location.vehicle_id, latitude: location.latitude, longitude: location.longitude,
            speed_kmh: location.speed_kmh, heading: location.heading, source: location.source,
            recorded_at: location.recorded_at, received_at: new Date().toISOString(),
          };
          this.history.update((rows) => [...rows, point]);
        }
      }),
      this.realtime.snapshots$.subscribe((vehicles) => {
        if (vehicles.length) this.live.set(vehicles);
      }),
    );
    this.loadDevices();
    this.loadGeofences();
    this.loadSimulatorStatus();
  }

  ngOnDestroy(): void {
    this.subscriptions.forEach((s) => s.unsubscribe());
  }

  private defaultFrom(): string {
    const d = new Date(Date.now() - 24 * 3600 * 1000);
    return this.toLocalInput(d);
  }

  private toLocalInput(date: Date): string {
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }

  setTab(tab: Tab): void {
    this.tab.set(tab);
  }

  loadLive(): void {
    this.loading.set(true);
    this.api.get<LiveVehicle[]>('/tracking/live').subscribe({
      next: (rows) => {
        this.live.set(rows);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load live vehicles');
      },
    });
  }

  selectVehicle(vehicleId: string): void {
    this.selectedVehicle.set(vehicleId);
    // Refresh the window so points recorded since the page loaded are included.
    this.historyFrom.set(this.defaultFrom());
    this.historyTo.set('');
    this.loadHistory();
  }

  loadHistory(): void {
    const vehicleId = this.selectedVehicle();
    if (!vehicleId) return;
    const from = this.historyFrom() ? new Date(this.historyFrom()).toISOString() : undefined;
    const to = this.historyTo() ? new Date(this.historyTo()).toISOString() : undefined;
    this.api.get<LocationPoint[]>(`/tracking/history/${vehicleId}`, { date_from: from, date_to: to, limit: 1000 }).subscribe({
      next: (rows) => this.history.set(rows),
      error: (error) => this.toast.apiError(error, 'Could not load location history'),
    });
  }

  clearSelection(): void {
    this.selectedVehicle.set(null);
    this.history.set([]);
  }

  markers(): MapMarker[] {
    const selected = this.selectedVehicle();
    return this.live()
      .filter((row) => row.latitude != null && row.longitude != null && (!selected || row.vehicle_id === selected))
      .map((row) => ({
        lat: row.latitude as number,
        lng: row.longitude as number,
        color: row.source === 'simulator' ? '#f59e0b' : row.online ? '#10b981' : '#94a3b8',
        popup: `${row.registration_number} · ${(row.speed_kmh ?? 0).toFixed(0)} km/h · ${row.source ?? 'no signal'}${row.source === 'simulator' ? ' (SIMULATED)' : ''}`,
      }));
  }

  route(): { lat: number; lng: number }[] {
    return this.history().map((point) => ({ lat: point.latitude, lng: point.longitude }));
  }

  // ---------- devices ----------
  loadDevices(): void {
    this.api.get<Page<GpsDevice>>('/tracking/devices', { page_size: 100 }).subscribe({
      next: (page) => this.devices.set(page.items),
      error: () => undefined,
    });
  }

  createDevice(): void {
    if (this.deviceForm.invalid) return;
    this.api.post<GpsDevice>('/tracking/devices', this.deviceForm.getRawValue()).subscribe({
      next: (device) => {
        this.createdDevice.set({ serial: device.serial_number, secret: device.device_secret ?? '' });
        this.toast.success('GPS device registered');
        this.deviceForm.reset({ provider: 'fleetflow_http' });
        this.loadDevices();
      },
      error: (error) => this.toast.apiError(error, 'Could not create device'),
    });
  }

  rotateSecret(device: GpsDevice): void {
    this.confirm.confirm({ title: 'Rotate device secret', message: 'The device must be reconfigured with the new secret. Continue?', confirmLabel: 'Rotate' }).subscribe((ok) => {
      if (!ok) return;
      this.api.post<{ device_secret: string }>(`/tracking/devices/${device.id}/rotate-secret`).subscribe({
        next: (result) => this.createdDevice.set({ serial: device.serial_number, secret: result.device_secret }),
        error: (error) => this.toast.apiError(error),
      });
    });
  }

  setDeviceStatus(device: GpsDevice, status: 'active' | 'inactive'): void {
    this.api.post(`/tracking/devices/${device.id}/status`, {}, { status }).subscribe({
      next: () => {
        this.toast.success(`Device ${status}`);
        this.loadDevices();
      },
      error: (error) => this.toast.apiError(error),
    });
  }

  copySecret(): void {
    const device = this.createdDevice();
    if (!device) return;
    void navigator.clipboard?.writeText(device.secret);
    this.toast.info('Secret copied to clipboard');
  }

  vehicleLabel(vehicleId: string): string {
    return this.refs.vehicles().find((v) => v.id === vehicleId)?.registration_number ?? vehicleId.slice(0, 8);
  }

  // ---------- geofences ----------
  loadGeofences(): void {
    this.api.get<Page<Geofence>>('/geofences', { page_size: 100 }).subscribe({ next: (page) => this.geofences.set(page.items), error: () => undefined });
    this.api.get<Page<Record<string, unknown>>>('/geofences/events', { page_size: 10 }).subscribe({ next: (page) => this.geofenceEvents.set(page.items), error: () => undefined });
  }

  createGeofence(): void {
    if (this.geofenceForm.invalid) return;
    this.api.post('/geofences', { ...this.geofenceForm.getRawValue(), shape: 'circle' }).subscribe({
      next: () => {
        this.toast.success('Geofence created');
        this.geofenceForm.reset({ center_latitude: 12.9716, center_longitude: 77.5946, radius_m: 1000, alert_on_enter: true, alert_on_exit: true });
        this.loadGeofences();
      },
      error: (error) => this.toast.apiError(error, 'Could not create geofence'),
    });
  }

  toggleGeofence(fence: Geofence): void {
    this.api.patch(`/geofences/${fence.id}`, { is_active: !fence.is_active }).subscribe({
      next: () => this.loadGeofences(),
      error: (error) => this.toast.apiError(error),
    });
  }

  // ---------- simulator ----------
  loadSimulatorStatus(): void {
    this.api.get<{ running: boolean; sessions?: { simulator_id: string; vehicle_id: string; points_sent: number }[] }>('/tracking/simulator/status').subscribe({
      next: (status) => this.simulatorStatus.set(status),
      error: () => undefined,
    });
  }

  startSimulator(): void {
    if (this.simulatorForm.invalid) return;
    this.api.post('/tracking/simulator/start', this.simulatorForm.getRawValue()).subscribe({
      next: () => {
        this.toast.success('Development simulator started (data is labeled as simulated)');
        this.loadSimulatorStatus();
      },
      error: (error) => this.toast.apiError(error, 'Could not start simulator'),
    });
  }

  stopSimulator(): void {
    this.api.post('/tracking/simulator/stop').subscribe({
      next: () => {
        this.toast.info('Simulator stopped');
        this.loadSimulatorStatus();
      },
      error: (error) => this.toast.apiError(error),
    });
  }

  sourceLabel(source?: string | null): string {
    if (!source) return 'no data';
    return source === 'device' ? 'GPS device' : source === 'mobile' ? 'Driver mobile' : source === 'simulator' ? 'SIMULATED' : source;
  }
}
