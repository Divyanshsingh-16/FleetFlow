
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';

import { ApiService } from '../../core/api.service';
import { Customer, Membership, Page } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-customers-page',
  imports: [ReactiveFormsModule, MatDialogModule, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent],
  templateUrl: './customers-page.html',
})
export class CustomersPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);

  @ViewChild('customerForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Customer[]>([]);
  readonly portalUsers = signal<Membership[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly search = signal('');
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly editingId = signal<string | null>(null);

  readonly columns: TableColumn[] = [
    { key: 'code', label: 'Code' },
    { key: 'name', label: 'Customer' },
    { key: 'contact_name', label: 'Contact' },
    { key: 'email', label: 'Email' },
    { key: 'city', label: 'City' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    name: ['', Validators.required],
    contact_name: [''],
    email: [''],
    phone: [''],
    address: [''],
    city: [''],
    country: [''],
    latitude: [null as number | null],
    longitude: [null as number | null],
    user_id: [''],
    notes: [''],
  });

  ngOnInit(): void {
    this.load();
    this.loadPortalUsers();
  }

  load(): void {
    this.loading.set(true);
    this.api.get<Page<Customer>>('/customers', { page: this.page(), page_size: this.pageSize(), search: this.search() || undefined }).subscribe({
      next: (result) => {
        this.rows.set(result.items);
        this.total.set(result.total);
        this.pages.set(result.pages);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load customers');
      },
    });
  }

  loadPortalUsers(): void {
    this.api.get<Membership[]>('/users').subscribe({
      next: (memberships) =>
        this.portalUsers.set(memberships.filter((m) => m.roles.some((role) => role.code === 'customer'))),
      error: () => undefined,
    });
  }

  openCreate(): void {
    this.editingId.set(null);
    this.form.reset({});
    this.dialog.open(this.formTemplate, { width: '620px', maxWidth: '95vw' });
  }

  openEdit(customer: Customer): void {
    this.editingId.set(customer.id);
    this.form.reset({
      name: customer.name,
      contact_name: customer.contact_name ?? '',
      email: customer.email ?? '',
      phone: customer.phone ?? '',
      address: customer.address ?? '',
      city: customer.city ?? '',
      country: customer.country ?? '',
      latitude: customer.latitude ?? null,
      longitude: customer.longitude ?? null,
      user_id: customer.user_id ?? '',
      notes: customer.notes ?? '',
    });
    this.dialog.open(this.formTemplate, { width: '620px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    for (const key of ['email', 'contact_name', 'phone', 'address', 'city', 'country', 'notes']) if (!value[key]) value[key] = null;
    if (!value['user_id']) value['user_id'] = null;
    const id = this.editingId();
    const request = id ? this.api.patch(`/customers/${id}`, value) : this.api.post('/customers', value);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success(id ? 'Customer updated' : 'Customer created');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save customer');
      },
    });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
