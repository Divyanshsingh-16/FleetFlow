
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Page, Shipment, Trip } from '../../core/models';
import { ReferenceDataService } from '../../core/reference-data.service';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { PageHeaderComponent } from '../../shared/page-header';
import { PaginationComponent } from '../../shared/pagination';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-trips-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DataTableComponent, PageHeaderComponent, PaginationComponent, StatusBadgeComponent],
  templateUrl: './trips-page.html',
})
export class TripsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);
  readonly refs = inject(ReferenceDataService);

  @ViewChild('tripForm') formTemplate!: TemplateRef<unknown>;
  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;
  @ViewChild('actionTemplate') actionTemplate!: TemplateRef<never>;

  readonly rows = signal<Trip[]>([]);
  readonly availableShipments = signal<Shipment[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly status = signal('');
  readonly page = signal(1);
  readonly pageSize = signal(20);
  readonly total = signal(0);
  readonly pages = signal(0);
  readonly selectedShipments = signal<Set<string>>(new Set());

  readonly columns: TableColumn[] = [
    { key: 'trip_number', label: 'Trip' },
    { key: 'vehicle_registration', label: 'Vehicle' },
    { key: 'driver_name', label: 'Driver' },
    { key: 'destination', label: 'Destination' },
    { key: 'planned_distance_km', label: 'Planned km', align: 'right' },
    { key: 'actual_distance_km', label: 'Actual km', align: 'right' },
    { key: 'status', label: 'Status' },
  ];

  readonly form = this.fb.nonNullable.group({
    start_location: ['', Validators.required],
    destination: ['', Validators.required],
    start_latitude: [12.9716],
    start_longitude: [77.5946],
    destination_latitude: [12.85],
    destination_longitude: [77.4],
    planned_distance_km: [0],
    estimated_start: [''],
    estimated_arrival: [''],
    vehicle_id: [''],
    driver_id: [''],
    notes: [''],
  });

  ngOnInit(): void {
    this.refs.load();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.get<Page<Trip>>('/trips', { page: this.page(), page_size: this.pageSize(), status: this.status() || undefined }).subscribe({
      next: (result) => {
        this.rows.set(result.items);
        this.total.set(result.total);
        this.pages.set(result.pages);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load trips');
      },
    });
  }

  openCreate(): void {
    this.selectedShipments.set(new Set());
    this.form.reset({ planned_distance_km: 0, start_latitude: 12.9716, start_longitude: 77.5946, destination_latitude: 12.85, destination_longitude: 77.4 });
    this.api.get<Page<Shipment>>('/shipments', { status: 'confirmed', page_size: 100 }).subscribe({
      next: (page) => this.availableShipments.set(page.items),
      error: () => this.availableShipments.set([]),
    });
    this.dialog.open(this.formTemplate, { width: '780px', maxWidth: '95vw' });
  }

  toggleShipment(id: string): void {
    const next = new Set(this.selectedShipments());
    if (next.has(id)) next.delete(id);
    else next.add(id);
    this.selectedShipments.set(next);
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    if (this.selectedShipments().size === 0) {
      this.toast.error('Select at least one confirmed shipment');
      return;
    }
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    if (!value['vehicle_id']) value['vehicle_id'] = null;
    if (!value['driver_id']) value['driver_id'] = null;
    if (!value['estimated_start']) value['estimated_start'] = null;
    if (!value['estimated_arrival']) value['estimated_arrival'] = null;
    value['shipment_ids'] = [...this.selectedShipments()];
    this.api.post<Trip>('/trips', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Trip created');
        this.load();
        this.refs.load(true);
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not create trip');
      },
    });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
