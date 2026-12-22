
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { DownloadService } from '../../core/download.service';
import { ReportTable } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { ChartComponent } from '../../shared/chart';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';

type AnalyticsMode = 'fleet' | 'deliveries' | 'drivers' | 'expenses';

const TITLES: Record<AnalyticsMode, { title: string; subtitle: string; report: string }> = {
  fleet: { title: 'Fleet Analytics', subtitle: 'Utilization, distance and maintenance cost per vehicle.', report: 'fleet' },
  deliveries: { title: 'Delivery Reports', subtitle: 'Shipment volume, success rate and delivery duration.', report: 'deliveries' },
  drivers: { title: 'Driver Performance', subtitle: 'Completed trips, deliveries, distance and success rate.', report: 'drivers' },
  expenses: { title: 'Expense Reports', subtitle: 'Operating expenses, fuel, maintenance and cost per kilometer.', report: 'expenses' },
};

@Component({
  selector: 'app-analytics-page',
  imports: [ChartComponent, DataTableComponent, PageHeaderComponent, ],
  templateUrl: './analytics-page.html',
})
export class AnalyticsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly downloads = inject(DownloadService);
  readonly auth = inject(AuthService);

  readonly mode = signal<AnalyticsMode>((this.route.snapshot.data['mode'] as AnalyticsMode) ?? 'fleet');
  readonly meta = computed(() => TITLES[this.mode()]);
  readonly data = signal<ReportTable | null>(null);
  readonly loading = signal(false);
  readonly dateFrom = signal('');
  readonly dateTo = signal('');

  readonly columns = computed<TableColumn[]>(() => {
    const rows = this.data()?.rows ?? [];
    const first = rows[0];
    if (!first) return [];
    return Object.keys(first).slice(0, 9).map((key) => ({ key, label: this.humanize(key) }));
  });

  readonly summaryEntries = computed(() => Object.entries(this.data()?.summary ?? {}));

  readonly chart = computed(() => {
    const data = this.data();
    if (!data) return { labels: [] as string[], datasets: [] as { label: string; data: number[]; backgroundColor: string | string[]; borderRadius: number }[] };
    const rows = data.rows;
    switch (this.mode()) {
      case 'fleet':
        return {
          labels: rows.map((r) => String(r['registration_number'] ?? '')),
          datasets: [
            { label: 'Distance km', data: rows.map((r) => Number(r['distance_km'] ?? 0)), backgroundColor: '#2563eb', borderRadius: 6 },
            { label: 'Maintenance cost', data: rows.map((r) => Number(r['maintenance_cost'] ?? 0)), backgroundColor: '#f59e0b', borderRadius: 6 },
          ],
        };
      case 'drivers':
        return {
          labels: rows.map((r) => String(r['full_name'] ?? '')),
          datasets: [{ label: 'Deliveries', data: rows.map((r) => Number(r['deliveries_completed'] ?? 0)), backgroundColor: '#10b981', borderRadius: 6 }],
        };
      case 'deliveries': {
        const counts = new Map<string, number>();
        for (const row of rows) counts.set(String(row['status']), (counts.get(String(row['status'])) ?? 0) + 1);
        return {
          labels: [...counts.keys()],
          datasets: [{ label: 'Shipments', data: [...counts.values()], backgroundColor: ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'], borderRadius: 6 }],
        };
      }
      default: {
        const summary = data.summary;
        const labels = ['Expenses', 'Fuel', 'Maintenance'];
        const values = [Number(summary['expenses'] ?? 0), Number(summary['fuel'] ?? 0), Number(summary['maintenance'] ?? 0)];
        return { labels, datasets: [{ label: 'Cost', data: values, backgroundColor: ['#2563eb', '#10b981', '#f59e0b'], borderRadius: 6 }] };
      }
    }
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<ReportTable>(`/analytics/${this.mode()}`, { date_from: this.dateFrom() || undefined, date_to: this.dateTo() || undefined })
      .subscribe({
        next: (data) => {
          this.data.set(data);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load analytics');
        },
      });
  }

  export(format: 'csv' | 'xlsx' | 'pdf'): void {
    this.downloads.download(`/reports/${this.meta().report}?format=${format}`, `fleetflow-${this.meta().report}.${format}`);
  }

  formatValue(value: unknown): string {
    if (value === null || value === undefined) return '–';
    if (typeof value === 'number') return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
    return String(value);
  }

  private humanize(key: string): string {
    return key.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase());
  }
}
