import { CurrencyPipe } from '@angular/common';
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ApiService } from '../../core/api.service';
import { FuelRecord, Page } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { ChartComponent } from '../../shared/chart';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';

interface FuelEfficiency {
  vehicle_id: string;
  distance_km: number;
  fuel_liters: number;
  fuel_cost: number;
  km_per_liter: number | null;
}

@Component({
  selector: 'app-fuel-page',
  imports: [ReactiveFormsModule, MatDialogModule, CurrencyPipe, DataTableComponent, PageHeaderComponent, PaginationComponent, ChartComponent],
  templateUrl: './fuel-page.html',
})
export class FuelPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('fuelForm') formTemplate!: TemplateRef<unknown>;

  readonly rows = signal<FuelRecord[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly vehicleFilter = signal('');
  readonly efficiencyVehicle = signal('');
  readonly efficiency = signal<FuelEfficiency | null>(null);
  readonly monthly = signal<{ month: string; liters: number; cost: number }[]>([]);

  readonly columns: TableColumn[] = [
    { key: 'filled_at', label: 'Date' },
    { key: 'vehicle_id', label: 'Vehicle' },
    { key: 'quantity', label: 'Liters', align: 'right' },
    { key: 'unit_price', label: 'Unit price', align: 'right' },
    { key: 'total_cost', label: 'Total', align: 'right' },
    { key: 'odometer', label: 'Odometer', align: 'right' },
    { key: 'station_name', label: 'Station' },
  ];

  readonly chart = signal<{ labels: string[]; datasets: { label: string; data: number[]; backgroundColor: string; borderRadius: number }[] }>({ labels: [], datasets: [] });

  readonly form = this.fb.nonNullable.group({
    vehicle_id: ['', Validators.required],
    driver_id: [''],
    trip_id: [''],
    fuel_type: ['diesel'],
    quantity: [0, [Validators.required, Validators.min(0.01)]],
    unit_price: [0, [Validators.required, Validators.min(0.01)]],
    odometer: [0],
    station_name: [''],
    filled_at: [new Date().toISOString().slice(0, 16), Validators.required],
  });

  ngOnInit(): void {
    this.refs.load();
    this.load();
    this.loadMonthly();
  }

  load(): void {
    this.loading.set(true);
    this.api.get<Page<FuelRecord>>('/fuel', { page: this.page(), page_size: this.pageSize(), vehicle_id: this.vehicleFilter() || undefined }).subscribe({
      next: (result) => {
        this.rows.set(result.items);
        this.total.set(result.total);
        this.pages.set(result.pages);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load fuel records');
      },
    });
  }

  loadMonthly(): void {
    this.api.get<{ month: string; liters: number; cost: number }[]>('/fuel/monthly-totals').subscribe({
      next: (rows) => {
        this.monthly.set(rows);
        this.chart.set({
          labels: rows.map((r) => new Date(r.month).toLocaleDateString(undefined, { month: 'short', year: '2-digit' })),
          datasets: [{ label: 'Fuel cost', data: rows.map((r) => r.cost), backgroundColor: '#2563eb', borderRadius: 6 }],
        });
      },
    });
  }

  openCreate(): void {
    this.form.reset({ fuel_type: 'diesel', filled_at: new Date().toISOString().slice(0, 16), quantity: 0, unit_price: 0 });
    this.dialog.open(this.formTemplate, { width: '640px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    if (!value['driver_id']) value['driver_id'] = null;
    if (!value['trip_id']) value['trip_id'] = null;
    if (!value['odometer']) value['odometer'] = null;
    value['filled_at'] = new Date(String(value['filled_at'])).toISOString();
    this.api.post<FuelRecord>('/fuel', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Fuel purchase recorded');
        this.load();
        this.loadMonthly();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not record fuel');
      },
    });
  }

  checkEfficiency(): void {
    if (!this.efficiencyVehicle()) return;
    this.api.get<FuelEfficiency>(`/fuel/efficiency/${this.efficiencyVehicle()}`).subscribe({
      next: (result) => this.efficiency.set(result),
      error: (error) => this.toast.apiError(error),
    });
  }

  vehicleLabel(vehicleId: string): string {
    return this.refs.vehicles().find((v) => v.id === vehicleId)?.registration_number ?? vehicleId.slice(0, 8);
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
