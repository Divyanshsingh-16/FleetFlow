import { DecimalPipe } from '@angular/common';
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { DownloadService } from '../../core/download.service';
import { ApiService } from '../../core/api.service';
import { ConfirmService } from '../../core/confirm.service';
import { Page, Vehicle } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-vehicles-page',
  imports: [
    ReactiveFormsModule, MatDialogModule, RouterLink, DecimalPipe,
    DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent,
  ],
  templateUrl: './vehicles-page.html',
})
export class VehiclesPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly downloads = inject(DownloadService);

  @ViewChild('vehicleForm') vehicleFormTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Vehicle[]>([]);
  readonly loading = signal(false);
  readonly search = signal('');
  readonly status = signal('');
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly saving = signal(false);
  readonly editingId = signal<string | null>(null);
  readonly today = new Date().toISOString().slice(0, 10);

  readonly columns: TableColumn[] = [
    { key: 'registration_number', label: 'Registration' },
    { key: 'name', label: 'Vehicle' },
    { key: 'vehicle_type', label: 'Type' },
    { key: 'capacity', label: 'Capacity', align: 'right' },
    { key: 'current_odometer', label: 'Odometer', align: 'right' },
    { key: 'insurance_expiry', label: 'Insurance expiry' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    registration_number: ['', Validators.required],
    name: ['', Validators.required],
    vehicle_type: ['truck', Validators.required],
    manufacturer: [''],
    model: [''],
    manufacturing_year: [new Date().getFullYear()],
    fuel_type: ['diesel'],
    capacity: [0],
    capacity_unit: ['kg'],
    current_odometer: [0],
    ownership_type: ['owned'],
    status: ['available'],
    registration_date: [''],
    insurance_expiry: [''],
    fitness_expiry: [''],
    permit_expiry: [''],
    pollution_expiry: [''],
    notes: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<Vehicle>>('/vehicles', {
        page: this.page(), page_size: this.pageSize(), search: this.search() || undefined,
        status: this.status() || undefined,
      })
      .subscribe({
        next: (page) => {
          this.rows.set(page.items);
          this.total.set(page.total);
          this.pages.set(page.pages);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load vehicles');
        },
      });
  }

  applyFilter(): void {
    this.page.set(1);
    this.load();
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }

  openCreate(): void {
    this.editingId.set(null);
    this.form.reset({ vehicle_type: 'truck', fuel_type: 'diesel', capacity_unit: 'kg', status: 'available', ownership_type: 'owned', manufacturing_year: new Date().getFullYear() });
    this.dialog.open(this.vehicleFormTemplate, { width: '760px', maxWidth: '95vw' });
  }

  openEdit(vehicle: Vehicle): void {
    this.editingId.set(vehicle.id);
    this.form.reset({
      registration_number: vehicle.registration_number,
      name: vehicle.name,
      vehicle_type: vehicle.vehicle_type,
      manufacturer: vehicle.manufacturer ?? '',
      model: vehicle.model ?? '',
      manufacturing_year: vehicle.manufacturing_year ?? new Date().getFullYear(),
      fuel_type: vehicle.fuel_type,
      capacity: Number(vehicle.capacity),
      capacity_unit: vehicle.capacity_unit,
      current_odometer: Number(vehicle.current_odometer),
      ownership_type: vehicle.ownership_type,
      status: vehicle.status,
      registration_date: vehicle.registration_date ?? '',
      insurance_expiry: vehicle.insurance_expiry ?? '',
      fitness_expiry: vehicle.fitness_expiry ?? '',
      permit_expiry: vehicle.permit_expiry ?? '',
      pollution_expiry: vehicle.pollution_expiry ?? '',
      notes: vehicle.notes ?? '',
    });
    this.dialog.open(this.vehicleFormTemplate, { width: '760px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue();
    const payload: Record<string, unknown> = { ...value };
    for (const key of ['registration_date', 'insurance_expiry', 'fitness_expiry', 'permit_expiry', 'pollution_expiry']) {
      if (!payload[key]) payload[key] = null;
    }
    const id = this.editingId();
    const request = id ? this.api.patch<Vehicle>(`/vehicles/${id}`, payload) : this.api.post<Vehicle>('/vehicles', payload);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success(id ? 'Vehicle updated' : 'Vehicle created');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save vehicle');
      },
    });
  }

  archive(vehicle: Vehicle): void {
    this.confirm
      .confirm({
        title: 'Archive vehicle',
        message: `Archive ${vehicle.registration_number}? It will disappear from active lists but history is retained.`,
        confirmLabel: 'Archive',
        danger: true,
      })
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.api.post(`/vehicles/${vehicle.id}/archive`).subscribe({
          next: () => {
            this.toast.success('Vehicle archived');
            this.load();
          },
          error: (error) => this.toast.apiError(error, 'Could not archive vehicle'),
        });
      });
  }
}
