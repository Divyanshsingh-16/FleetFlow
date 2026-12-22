
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ToastService } from '../../core/toast.service';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';
import { EmptyStateComponent } from '../../shared/empty-state';

interface BoardTrip {
  id: string;
  trip_number: string;
  status: string;
  start_location: string;
  destination: string;
  vehicle: string | null;
  driver: string | null;
  estimated_start: string | null;
  shipments: number;
}

interface BoardVehicle { id: string; registration_number: string; name: string; capacity: number; capacity_unit: string }
interface BoardDriver { id: string; full_name: string; phone: string }
interface BoardShipment { id: string; shipment_number: string; status: string; customer: string | null; pickup_address: string; delivery_address: string; priority: string; cargo_weight: number }

interface DispatchBoard {
  columns: Record<string, BoardTrip[]>;
  available_vehicles: BoardVehicle[];
  available_drivers: BoardDriver[];
  unassigned_shipments: BoardShipment[];
}

@Component({
  selector: 'app-dispatch-board-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  templateUrl: './dispatch-board-page.html',
})
export class DispatchBoardPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);

  @ViewChild('assignDialog') assignTemplate!: TemplateRef<unknown>;
  @ViewChild('createDialog') createTemplate!: TemplateRef<unknown>;

  readonly board = signal<DispatchBoard | null>(null);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly assignTarget = signal<BoardTrip | null>(null);
  readonly selected = signal<Set<string>>(new Set());
  readonly columnOrder = ['draft', 'scheduled', 'in_progress', 'completed'];

  readonly assignForm = this.fb.nonNullable.group({ vehicle_id: [''], driver_id: [''] });
  readonly createForm = this.fb.nonNullable.group({
    start_location: ['', Validators.required],
    destination: ['', Validators.required],
    vehicle_id: [''],
    driver_id: [''],
    planned_distance_km: [0],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.get<DispatchBoard>('/dispatch/board').subscribe({
      next: (board) => {
        this.board.set(board);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load dispatch board');
      },
    });
  }

  column(key: string): BoardTrip[] {
    return this.board()?.columns[key] ?? [];
  }

  toggle(id: string): void {
    const next = new Set(this.selected());
    next.has(id) ? next.delete(id) : next.add(id);
    this.selected.set(next);
  }

  selectedShipments(): BoardShipment[] {
    return (this.board()?.unassigned_shipments ?? []).filter((s) => this.selected().has(s.id));
  }

  openAssign(trip: BoardTrip): void {
    this.assignTarget.set(trip);
    this.assignForm.reset({ vehicle_id: '', driver_id: '' });
    this.dialog.open(this.assignTemplate, { width: '480px' });
  }

  assign(): void {
    const trip = this.assignTarget();
    if (!trip) return;
    this.saving.set(true);
    const value = this.assignForm.getRawValue();
    this.api.post(`/trips/${trip.id}/assign`, { vehicle_id: value.vehicle_id || null, driver_id: value.driver_id || null }).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Trip dispatched');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not assign trip');
      },
    });
  }

  openCreate(): void {
    if (this.selected().size === 0) {
      this.toast.error('Select shipments from the backlog first');
      return;
    }
    const shipments = this.selectedShipments();
    this.createForm.reset({
      start_location: shipments[0]?.pickup_address ?? '',
      destination: shipments[0]?.delivery_address ?? '',
      planned_distance_km: 0,
    });
    this.dialog.open(this.createTemplate, { width: '520px' });
  }

  createTrip(): void {
    if (this.createForm.invalid) return;
    this.saving.set(true);
    const value = this.createForm.getRawValue() as Record<string, unknown>;
    if (!value['vehicle_id']) value['vehicle_id'] = null;
    if (!value['driver_id']) value['driver_id'] = null;
    value['shipment_ids'] = [...this.selected()];
    this.api.post('/trips', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.selected.set(new Set());
        this.toast.success('Trip created and queued for dispatch');
        this.load();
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
