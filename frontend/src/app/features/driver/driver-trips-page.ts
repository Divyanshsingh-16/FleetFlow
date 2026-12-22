
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { Page, Trip } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-driver-trips-page',
  imports: [RouterLink, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  template: `
    <app-page-header title="My Trips" subtitle="Trips assigned to you by dispatch.">
      <button class="ff-btn-secondary" type="button" (click)="load()"><span class="material-symbols-outlined !text-[18px]">refresh</span> Refresh</button>
    </app-page-header>

    <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      @for (trip of rows(); track trip.id) {
        <div class="ff-card p-4">
          <div class="flex items-start justify-between">
            <div>
              <p class="text-sm font-bold text-slate-900">{{ trip.trip_number }}</p>
              <p class="text-[11px] text-slate-400">{{ trip.vehicle_registration || 'No vehicle' }}</p>
            </div>
            <app-status-badge [status]="trip.status" />
          </div>
          <p class="mt-2 text-xs text-slate-600">{{ trip.start_location }} → {{ trip.destination }}</p>
          <p class="mt-1 text-[11px] text-slate-400">{{ trip.shipment_ids.length }} shipment(s) · planned {{ trip.planned_distance_km || '–' }} km</p>
          <div class="mt-3 flex items-center justify-between">
            <a class="ff-btn-secondary !text-xs" [routerLink]="['/trips', trip.id]">Open trip</a>
            @if (trip.status === 'scheduled') {
              <button class="ff-btn-primary !text-xs" type="button" (click)="start(trip)">Start trip</button>
            }
          </div>
        </div>
      } @empty {
        <div class="md:col-span-2 xl:col-span-3">
          <app-empty-state title="No trips assigned" message="Dispatch will assign trips to you. Check back after they plan your route." icon="route" />
        </div>
      }
    </div>
  `,
})
export class DriverTripsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  readonly rows = signal<Trip[]>([]);

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.api.get<Page<Trip>>('/trips', { page_size: 50 }).subscribe({
      next: (page) => this.rows.set(page.items),
      error: (error) => this.toast.apiError(error, 'Could not load your trips'),
    });
  }

  start(trip: Trip): void {
    this.api.post(`/trips/${trip.id}/start`).subscribe({
      next: () => {
        this.toast.success('Trip started. Drive safely!');
        this.load();
      },
      error: (error) => this.toast.apiError(error, 'Could not start trip'),
    });
  }
}
