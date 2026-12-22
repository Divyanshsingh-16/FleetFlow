
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Page, Shipment } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-shipments-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent],
  templateUrl: './shipments-page.html',
})
export class ShipmentsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('shipmentForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Shipment[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly search = signal('');
  readonly status = signal('');
  readonly priority = signal('');
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);

  readonly statuses = ['draft', 'confirmed', 'assigned', 'picked_up', 'in_transit', 'out_for_delivery', 'delivered', 'failed_delivery', 'on_hold', 'cancelled'];

  readonly columns: TableColumn[] = [
    { key: 'shipment_number', label: 'Shipment' },
    { key: 'customer_name', label: 'Customer' },
    { key: 'delivery_address', label: 'Destination' },
    { key: 'priority', label: 'Priority' },
    { key: 'expected_delivery_at', label: 'Expected delivery' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    customer_id: ['', Validators.required],
    pickup_address: ['', Validators.required],
    pickup_latitude: [12.9716],
    pickup_longitude: [77.5946],
    delivery_address: ['', Validators.required],
    delivery_latitude: [12.85],
    delivery_longitude: [77.4],
    cargo_description: [''],
    cargo_weight: [0],
    priority: ['normal'],
    expected_pickup_at: [''],
    expected_delivery_at: [''],
    special_instructions: [''],
    status: ['draft'],
  });

  ngOnInit(): void {
    this.refs.load();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api
      .get<Page<Shipment>>('/shipments', {
        page: this.page(), page_size: this.pageSize(), search: this.search() || undefined,
        status: this.status() || undefined, priority: this.priority() || undefined,
      })
      .subscribe({
        next: (result) => {
          this.rows.set(result.items);
          this.total.set(result.total);
          this.pages.set(result.pages);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.toast.apiError(error, 'Could not load shipments');
        },
      });
  }

  openCreate(): void {
    this.form.reset({ priority: 'normal', status: 'draft', pickup_latitude: 12.9716, pickup_longitude: 77.5946, delivery_latitude: 12.85, delivery_longitude: 77.4, cargo_weight: 0 });
    this.dialog.open(this.formTemplate, { width: '760px', maxWidth: '95vw' });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    for (const key of ['expected_pickup_at', 'expected_delivery_at']) if (!value[key]) value[key] = null;
    this.api.post<Shipment>('/shipments', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Shipment created');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not create shipment');
      },
    });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }

  dateOnly(value?: string | null): string {
    return value ? value.slice(0, 10) : '–';
  }
}
