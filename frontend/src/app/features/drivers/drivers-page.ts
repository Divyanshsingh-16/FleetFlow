
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ConfirmService } from '../../core/confirm.service';
import { Driver, Page } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-drivers-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent],
  templateUrl: './drivers-page.html',
})
export class DriversPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);

  @ViewChild('driverForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Driver[]>([]);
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
    { key: 'full_name', label: 'Driver' },
    { key: 'phone', label: 'Phone' },
    { key: 'license_number', label: 'License' },
    { key: 'license_expiry', label: 'License expiry' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    full_name: ['', Validators.required],
    email: [''],
    phone: ['', Validators.required],
    address: [''],
    date_of_birth: [''],
    license_number: ['', Validators.required],
    license_type: ['commercial'],
    license_expiry: [''],
    joined_on: [''],
    emergency_contact: [''],
    status: ['available'],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<Driver>>('/drivers', { page: this.page(), page_size: this.pageSize(), search: this.search() || undefined, status: this.status() || undefined })
      .subscribe({
        next: (result) => {
          this.rows.set(result.items);
          this.total.set(result.total);
          this.pages.set(result.pages);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load drivers');
        },
      });
  }

  applyFilter(): void {
    this.page.set(1);
    this.load();
  }

  openCreate(): void {
    this.editingId.set(null);
    this.form.reset({ license_type: 'commercial', status: 'available' });
    this.dialog.open(this.formTemplate, { width: '720px', maxWidth: '95vw' });
  }

  openEdit(driver: Driver): void {
    this.editingId.set(driver.id);
    this.form.reset({
      full_name: driver.full_name,
      email: driver.email ?? '',
      phone: driver.phone,
      address: driver.address ?? '',
      date_of_birth: driver.date_of_birth ?? '',
      license_number: driver.license_number,
      license_type: driver.license_type,
      license_expiry: driver.license_expiry ?? '',
      joined_on: driver.joined_on ?? '',
      emergency_contact: driver.emergency_contact ?? '',
      status: driver.status,
    });
    this.dialog.open(this.formTemplate, { width: '720px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    for (const key of ['email', 'date_of_birth', 'license_expiry', 'joined_on', 'address', 'emergency_contact']) {
      if (!value[key]) value[key] = null;
    }
    const id = this.editingId();
    const request = id ? this.api.patch<Driver>(`/drivers/${id}`, value) : this.api.post<Driver>('/drivers', value);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success(id ? 'Driver updated' : 'Driver created');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save driver');
      },
    });
  }

  archive(driver: Driver): void {
    this.confirm
      .confirm({ title: 'Archive driver', message: `Archive ${driver.full_name}? History is retained.`, confirmLabel: 'Archive', danger: true })
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.api.post(`/drivers/${driver.id}/archive`).subscribe({
          next: () => {
            this.toast.success('Driver archived');
            this.load();
          },
          error: (error) => this.toast.apiError(error, 'Could not archive driver'),
        });
      });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
