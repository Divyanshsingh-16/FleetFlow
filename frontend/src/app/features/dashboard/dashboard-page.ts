import { CurrencyPipe, DatePipe, DecimalPipe, NgTemplateOutlet, PercentPipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Dashboard, DriverPerformance } from '../../core/models';
import { ChartComponent } from '../../shared/chart';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { MapComponent } from '../../shared/map';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatCardComponent } from '../../shared/stat-card';
import { StatusBadgeComponent } from '../../shared/status-badge';
import { MapMarker } from '../../core/map-provider';
import { ToastService } from '../../core/toast.service';

const PALETTE = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'];

@Component({
  selector: 'app-dashboard-page',
  imports: [
    StatCardComponent, ChartComponent, MapComponent, DataTableComponent, StatusBadgeComponent,
    PageHeaderComponent, DatePipe, CurrencyPipe, DecimalPipe, PercentPipe, NgTemplateOutlet, RouterLink,
  ],
  templateUrl: './dashboard-page.html',
})
export class DashboardPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  readonly auth = inject(AuthService);

  readonly data = signal<Dashboard | null>(null);
  readonly loading = signal(true);
  readonly dateFrom = signal('');
  readonly dateTo = signal('');

  readonly currency = computed(() => this.auth.activeCompany()?.currency ?? 'USD');
  readonly kpis = computed(() => {
    const k = this.data()?.kpis;
    return [
      { label: 'Total Vehicles', value: k?.total_vehicles ?? 0, icon: 'local_shipping', tone: 'default' as const },
      { label: 'Active Vehicles', value: k?.active_vehicles ?? 0, icon: 'route', tone: 'info' as const },
      { label: 'Available Vehicles', value: k?.available_vehicles ?? 0, icon: 'check_circle', tone: 'success' as const },
      { label: 'Under Maintenance', value: k?.vehicles_under_maintenance ?? 0, icon: 'build', tone: 'warning' as const },
      { label: 'Total Drivers', value: k?.total_drivers ?? 0, icon: 'badge', tone: 'default' as const },
      { label: 'Active Trips', value: k?.active_trips ?? 0, icon: 'alt_route', tone: 'info' as const },
      { label: 'Pending Deliveries', value: k?.pending_deliveries ?? 0, icon: 'pending_actions', tone: 'warning' as const },
      { label: 'Completed Deliveries', value: k?.completed_deliveries ?? 0, icon: 'task_alt', tone: 'success' as const },
      { label: 'Monthly Expenses', value: this.money(k?.monthly_expenses ?? 0), icon: 'payments', tone: 'danger' as const },
      { label: 'Fleet Utilization', value: `${(k?.fleet_utilization ?? 0).toFixed(1)}%`, icon: 'speed', tone: 'info' as const },
    ];
  });

  readonly shipmentTrend = computed(() => {
    const trend = this.data()?.shipment_trend ?? [];
    return {
      labels: trend.map((r) => this.month(r.month)),
      datasets: [
        { label: 'Created', data: trend.map((r) => r.created), borderColor: PALETTE[0], backgroundColor: 'rgba(37,99,235,.12)', fill: true, tension: 0.35 },
        { label: 'Delivered', data: trend.map((r) => r.delivered), borderColor: PALETTE[1], backgroundColor: 'rgba(16,185,129,.10)', fill: true, tension: 0.35 },
      ],
    };
  });

  readonly utilization = computed(() => {
    const rows = this.data()?.fleet_utilization_by_status ?? [];
    return {
      labels: rows.map((r) => r.status.replaceAll('_', ' ')),
      datasets: [{ label: 'Vehicles', data: rows.map((r) => r.count), backgroundColor: rows.map((_, i) => PALETTE[i % PALETTE.length]), borderWidth: 0 }],
    };
  });

  readonly fuelChart = computed(() => {
    const rows = this.data()?.fuel_consumption ?? [];
    return {
      labels: rows.map((r) => this.month(r.month)),
      datasets: [{ label: 'Fuel liters', data: rows.map((r) => r.liters), backgroundColor: PALETTE[0], borderRadius: 6 }],
    };
  });

  readonly expenseChart = computed(() => {
    const rows = this.data()?.monthly_expenses ?? [];
    return {
      labels: rows.map((r) => this.month(r.month)),
      datasets: [{ label: 'Operating expenses', data: rows.map((r) => r.amount), borderColor: PALETTE[3], backgroundColor: 'rgba(239,68,68,.12)', fill: true, tension: 0.35 }],
    };
  });

  readonly driverChart = computed(() => {
    const rows = [...(this.data()?.driver_performance ?? [])].reverse();
    return {
      labels: rows.map((r) => r.full_name),
      datasets: [{ label: 'Deliveries', data: rows.map((r) => r.deliveries_completed), backgroundColor: PALETTE[1], borderRadius: 6 }],
    };
  });

  readonly mapMarkers = computed<MapMarker[]>(() =>
    (this.data()?.fleet_map ?? []).map((row) => ({
      lat: row.latitude,
      lng: row.longitude,
      color: row.source === 'simulator' ? '#f59e0b' : '#10b981',
      popup: `${row.registration_number ?? 'Vehicle'} · ${row.speed_kmh?.toFixed?.(0) ?? 0} km/h${row.source === 'simulator' ? ' (simulated)' : ''}`,
    })),
  );

  readonly shipmentColumns: TableColumn[] = [
    { key: 'shipment_number', label: 'Shipment' },
    { key: 'customer', label: 'Customer' },
    { key: 'pickup_address', label: 'Pickup' },
    { key: 'status', label: 'Status' },
    { key: 'expected_delivery_at', label: 'Expected delivery' },
  ];

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Dashboard>('/analytics/dashboard', { date_from: this.dateFrom() || undefined, date_to: this.dateTo() || undefined })
      .subscribe({
        next: (data) => {
          this.data.set(data);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load the dashboard');
        },
      });
  }

  topDrivers(): DriverPerformance[] {
    return (this.data()?.driver_performance ?? []).slice(0, 5);
  }

  money(value: number): string {
    return new Intl.NumberFormat(undefined, { style: 'currency', currency: this.currency(), maximumFractionDigits: 0 }).format(value);
  }

  month(value: string | null | undefined): string {
    if (!value) return '–';
    return new Date(value).toLocaleDateString(undefined, { month: 'short', year: '2-digit' });
  }

  rowNumber(row: Record<string, unknown>, key: string): string {
    const value = row[key];
    if (value === null || value === undefined) return '–';
    if (typeof value === 'number') return value.toLocaleString();
    return String(value);
  }
}
