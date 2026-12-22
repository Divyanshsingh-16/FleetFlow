import { CurrencyPipe, DatePipe, DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { DownloadService } from '../../core/download.service';
import { FuelRecord, MaintenanceRecord, Page } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { ChartComponent } from '../../shared/chart';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatCardComponent } from '../../shared/stat-card';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-cost-analytics-page',
  imports: [CurrencyPipe, DatePipe, DecimalPipe, RouterLink, ChartComponent, StatCardComponent, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  template: `
    <app-page-header [title]="mode() === 'fuel' ? 'Fuel Costs' : 'Maintenance Costs'" [subtitle]="mode() === 'fuel' ? 'Fuel spend, consumption and cost efficiency.' : 'Workshop spend, service history and cost trends.'">
      @if (auth.can('reports:export')) {
        <button class="ff-btn-secondary" type="button" (click)="exportCsv()"><span class="material-symbols-outlined !text-[18px]">download</span> Export CSV</button>
      }
      <a class="ff-btn-secondary" routerLink="/analytics/expenses">Full expense report</a>
    </app-page-header>

    <div class="grid grid-cols-2 gap-3 xl:grid-cols-4">
      <app-stat-card label="Total spend" [value]="totalLabel()" icon="payments" tone="danger" />
      <app-stat-card label="Entries" [value]="entries().length" icon="receipt_long" />
      <app-stat-card label="Average / entry" [value]="averageLabel()" icon="functions" tone="info" />
      <app-stat-card label="Peak month" [value]="peakMonth()" icon="trending_up" tone="warning" />
    </div>

    <div class="mt-4 grid gap-4 xl:grid-cols-3">
      <div class="ff-card p-4 xl:col-span-2">
        <h2 class="text-sm font-bold text-slate-800">Monthly cost trend</h2>
        <div class="mt-2"><app-chart type="bar" [labels]="chart().labels" [datasets]="chart().datasets" height="220px" /></div>
      </div>
      <div class="ff-card p-4">
        <h2 class="text-sm font-bold text-slate-800">Filters</h2>
        <label class="ff-label mt-3">From</label>
        <input type="date" class="ff-input" [value]="dateFrom()" (change)="dateFrom.set($any($event.target).value)" />
        <label class="ff-label mt-3">To</label>
        <input type="date" class="ff-input" [value]="dateTo()" (change)="dateTo.set($any($event.target).value)" />
        <p class="mt-3 text-[11px] leading-5 text-slate-400">Cost per kilometer and cross-module totals are available in Expense Reports.</p>
      </div>
    </div>

    <div class="mt-4 ff-card overflow-hidden">
      <div class="ff-card-header"><h2 class="text-sm font-bold text-slate-800">{{ mode() === 'fuel' ? 'Fuel purchases' : 'Service records' }}</h2></div>
      <div class="overflow-x-auto">
        @if (mode() === 'fuel') {
          <table class="ff-table">
            <thead><tr><th>Date</th><th>Vehicle</th><th>Liters</th><th>Unit price</th><th>Total</th><th>Station</th></tr></thead>
            <tbody>
              @for (row of filteredFuel(); track row.id) {
                <tr>
                  <td>{{ row.filled_at | date: 'mediumDate' }}</td>
                  <td class="font-medium">{{ vehicleLabel(row.vehicle_id) }}</td>
                  <td>{{ row.quantity | number: '1.0-2' }}</td>
                  <td>{{ row.unit_price | number: '1.2-3' }}</td>
                  <td class="font-semibold">{{ row.total_cost | currency }}</td>
                  <td>{{ row.station_name || '–' }}</td>
                </tr>
              } @empty {
                <tr><td colspan="6"><app-empty-state title="No fuel records" icon="local_gas_station" /></td></tr>
              }
            </tbody>
          </table>
        } @else {
          <table class="ff-table">
            <thead><tr><th>Date</th><th>Vehicle</th><th>Service</th><th>Odometer</th><th>Cost</th><th>Status</th></tr></thead>
            <tbody>
              @for (row of filteredMaintenance(); track row.id) {
                <tr>
                  <td>{{ row.service_date }}</td>
                  <td class="font-medium">{{ vehicleLabel(row.vehicle_id) }}</td>
                  <td>{{ row.service_type }}</td>
                  <td>{{ row.odometer || '–' }}</td>
                  <td class="font-semibold">{{ row.total_cost | currency }}</td>
                  <td><app-status-badge [status]="row.status" /></td>
                </tr>
              } @empty {
                <tr><td colspan="6"><app-empty-state title="No maintenance records" icon="build" /></td></tr>
              }
            </tbody>
          </table>
        }
      </div>
    </div>
  `,
})
export class CostAnalyticsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly downloads = inject(DownloadService);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  readonly mode = signal<'fuel' | 'maintenance'>((this.route.snapshot.data['mode'] as 'fuel' | 'maintenance') ?? 'fuel');
  readonly fuelRows = signal<FuelRecord[]>([]);
  readonly maintenanceRows = signal<MaintenanceRecord[]>([]);
  readonly dateFrom = signal('');
  readonly dateTo = signal('');
  readonly chart = signal<{ labels: string[]; datasets: { label: string; data: number[]; backgroundColor: string; borderRadius: number }[] }>({ labels: [], datasets: [] });

  ngOnInit(): void {
    this.refs.load();
    if (this.mode() === 'fuel') this.loadFuel();
    else this.loadMaintenance();
  }

  loadFuel(): void {
    this.api.get<Page<FuelRecord>>('/fuel', { page_size: 100, sort: 'filled_at', order: 'asc' }).subscribe({
      next: (page) => {
        this.fuelRows.set(page.items);
        this.rebuildChart();
      },
      error: (error) => this.toast.apiError(error, 'Could not load fuel records'),
    });
  }

  loadMaintenance(): void {
    this.api.get<Page<MaintenanceRecord>>('/maintenance', { page_size: 100, sort: 'service_date', order: 'asc' }).subscribe({
      next: (page) => {
        this.maintenanceRows.set(page.items);
        this.rebuildChart();
      },
      error: (error) => this.toast.apiError(error, 'Could not load maintenance records'),
    });
  }

  entries(): { id: string; date: string; cost: number }[] {
    if (this.mode() === 'fuel') {
      return this.fuelRows().map((row) => ({ id: row.id, date: String(row.filled_at).slice(0, 10), cost: Number(row.total_cost) }));
    }
    return this.maintenanceRows().map((row) => ({ id: row.id, date: row.service_date, cost: Number(row.total_cost) }));
  }

  filteredFuel(): FuelRecord[] {
    return this.fuelRows().filter((row) => this.inRange(String(row.filled_at).slice(0, 10)));
  }

  filteredMaintenance(): MaintenanceRecord[] {
    return this.maintenanceRows().filter((row) => this.inRange(row.service_date));
  }

  private inRange(value: string): boolean {
    if (this.dateFrom() && value < this.dateFrom()) return false;
    if (this.dateTo() && value > this.dateTo()) return false;
    return true;
  }

  private rebuildChart(): void {
    const buckets = new Map<string, number>();
    for (const entry of this.entries().filter((e) => this.inRange(e.date))) {
      const key = entry.date.slice(0, 7);
      buckets.set(key, (buckets.get(key) ?? 0) + entry.cost);
    }
    const labels = [...buckets.keys()].sort();
    this.chart.set({
      labels,
      datasets: [{ label: this.mode() === 'fuel' ? 'Fuel cost' : 'Maintenance cost', data: labels.map((l) => buckets.get(l) ?? 0), backgroundColor: this.mode() === 'fuel' ? '#2563eb' : '#f59e0b', borderRadius: 6 }],
    });
  }

  totalLabel(): string {
    const total = this.entries().filter((e) => this.inRange(e.date)).reduce((sum, e) => sum + e.cost, 0);
    return new Intl.NumberFormat(undefined, { style: 'currency', currency: this.auth.activeCompany()?.currency ?? 'USD', maximumFractionDigits: 0 }).format(total);
  }

  averageLabel(): string {
    const entries = this.entries().filter((e) => this.inRange(e.date));
    if (!entries.length) return '–';
    return new Intl.NumberFormat(undefined, { style: 'currency', currency: this.auth.activeCompany()?.currency ?? 'USD', maximumFractionDigits: 0 }).format(entries.reduce((s, e) => s + e.cost, 0) / entries.length);
  }

  peakMonth(): string {
    const labels = this.chart().labels;
    const values = this.chart().datasets[0]?.data ?? [];
    if (!labels.length) return '–';
    let index = 0;
    values.forEach((value, i) => {
      if (value > values[index]) index = i;
    });
    return labels[index] ?? '–';
  }

  vehicleLabel(vehicleId: string): string {
    return this.refs.vehicles().find((v) => v.id === vehicleId)?.registration_number ?? vehicleId.slice(0, 8);
  }

  exportCsv(): void {
    this.downloads.download('/reports/expenses?format=csv', 'fleetflow-expenses.csv');
  }
}
