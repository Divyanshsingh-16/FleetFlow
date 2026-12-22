import { CurrencyPipe } from '@angular/common';
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ApiService } from '../../core/api.service';
import { MaintenanceRecord, MaintenanceVendor, Page } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-maintenance-page',
  imports: [ReactiveFormsModule, MatDialogModule, CurrencyPipe, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent],
  templateUrl: './maintenance-page.html',
})
export class MaintenancePageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('recordForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;

  readonly tab = signal<'records' | 'vendors'>('records');
  readonly rows = signal<MaintenanceRecord[]>([]);
  readonly vendors = signal<MaintenanceVendor[]>([]);
  readonly upcoming = signal<MaintenanceRecord[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly vehicleFilter = signal('');

  readonly columns: TableColumn[] = [
    { key: 'service_type', label: 'Service' },
    { key: 'vehicle_id', label: 'Vehicle' },
    { key: 'service_date', label: 'Date' },
    { key: 'odometer', label: 'Odometer', align: 'right' },
    { key: 'total_cost', label: 'Cost', align: 'right' },
    { key: 'next_service_date', label: 'Next service' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    vehicle_id: ['', Validators.required],
    vendor_id: [''],
    service_type: ['', Validators.required],
    service_date: [new Date().toISOString().slice(0, 10), Validators.required],
    odometer: [0],
    description: [''],
    parts_cost: [0],
    labor_cost: [0],
    status: ['completed'],
    next_service_date: [''],
    next_service_odometer: [0],
  });

  readonly vendorForm = this.fb.nonNullable.group({ name: ['', Validators.required], phone: [''], contact_name: [''] });

  ngOnInit(): void {
    this.refs.load();
    this.load();
    this.loadVendors();
    this.loadUpcoming();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<MaintenanceRecord>>('/maintenance', { page: this.page(), page_size: this.pageSize(), vehicle_id: this.vehicleFilter() || undefined })
      .subscribe({
        next: (result) => {
          this.rows.set(result.items);
          this.total.set(result.total);
          this.pages.set(result.pages);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load maintenance records');
        },
      });
  }

  loadVendors(): void {
    this.api.get<MaintenanceVendor[]>('/maintenance/vendors').subscribe({ next: (rows) => this.vendors.set(rows), error: () => undefined });
  }

  loadUpcoming(): void {
    this.api.get<MaintenanceRecord[]>('/maintenance/upcoming').subscribe({ next: (rows) => this.upcoming.set(rows), error: () => undefined });
  }

  openCreate(): void {
    this.form.reset({ service_date: new Date().toISOString().slice(0, 10), status: 'completed', parts_cost: 0, labor_cost: 0 });
    this.dialog.open(this.formTemplate, { width: '720px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    for (const key of ['vendor_id', 'next_service_date']) if (!value[key]) value[key] = null;
    if (!value['odometer']) value['odometer'] = null;
    if (!value['next_service_odometer']) value['next_service_odometer'] = null;
    this.api.post('/maintenance', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Maintenance record created');
        this.load();
        this.loadUpcoming();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save maintenance record');
      },
    });
  }

  addVendor(): void {
    if (this.vendorForm.invalid) return;
    this.api.post('/maintenance/vendors', this.vendorForm.getRawValue()).subscribe({
      next: () => {
        this.toast.success('Vendor added');
        this.vendorForm.reset({ name: '', phone: '', contact_name: '' });
        this.loadVendors();
      },
      error: (error) => this.toast.apiError(error),
    });
  }

  complete(record: MaintenanceRecord): void {
    this.api.patch(`/maintenance/${record.id}`, { status: 'completed' }).subscribe({
      next: () => {
        this.toast.success('Maintenance completed');
        this.load();
        this.loadUpcoming();
      },
      error: (error) => this.toast.apiError(error),
    });
  }

  vehicleLabel(vehicleId: string): string {
    const vehicle = this.refs.vehicles().find((v) => v.id === vehicleId);
    return vehicle ? vehicle.registration_number : vehicleId.slice(0, 8);
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
