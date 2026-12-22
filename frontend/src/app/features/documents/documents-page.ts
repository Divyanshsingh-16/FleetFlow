
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { ApiService } from '../../core/api.service';
import { DownloadService } from '../../core/download.service';
import { Vehicle, VehicleDocument } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { DataTableComponent, TableColumn } from '../../shared/data-table';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';

interface ExpiringDocument {
  vehicle_id: string | null;
  registration_number: string | null;
  document: string;
  expires_on: string | null;
  days_left: number | null;
  driver_name?: string;
}

@Component({
  selector: 'app-documents-page',
  imports: [ReactiveFormsModule, RouterLink, DataTableComponent, EmptyStateComponent, PageHeaderComponent, ],
  template: `
    <app-page-header title="Vehicle Documents" subtitle="Compliance expiries across insurance, fitness, permits and pollution certificates." />

    <ng-template #cellTemplate let-row let-value="value" let-column="column">
      @switch (column.key) {
        @case ('days_left') {
          <span [class]="row.days_left !== null && row.days_left < 0 ? 'text-red-600 font-semibold' : row.days_left !== null && row.days_left <= 14 ? 'text-amber-600 font-semibold' : ''">
            {{ row.days_left ?? '–' }}
          </span>
        }
        @case ('registration_number') {
          @if (row.vehicle_id) {
            <a class="font-semibold text-brand-600 hover:underline" [routerLink]="['/vehicles', row.vehicle_id]">{{ row.driver_name || row.registration_number }}</a>
          } @else { {{ row.driver_name }} }
        }
        @default { {{ value ?? '–' }} }
      }
    </ng-template>

    <div class="grid gap-4 xl:grid-cols-3">
      <div class="ff-card overflow-hidden xl:col-span-2">
        <div class="ff-card-header">
          <h2 class="text-sm font-bold text-slate-800">Expiring within</h2>
          <select class="ff-input !w-auto !py-1.5" [value]="withinDays()" (change)="withinDays.set(+$any($event.target).value); load()">
            @for (days of [7, 30, 60, 90, 365]; track days) { <option [value]="days">{{ days }} days</option> }
          </select>
        </div>
        <app-data-table [columns]="columns" [rows]="$any(rows())" [loading]="loading()" [cell]="cellTemplate" emptyTitle="No expiring documents" emptyMessage="Every document is valid for the selected window." />
      </div>

      <div class="ff-card p-4">
        <h2 class="text-sm font-bold text-slate-800">Browse documents</h2>
        <label class="ff-label mt-3">Vehicle</label>
        <select class="ff-input" [value]="vehicleId()" (change)="vehicleId.set($any($event.target).value); loadDocuments()">
          <option value="">Select a vehicle</option>
          @for (vehicle of vehicles(); track vehicle.id) { <option [value]="vehicle.id">{{ vehicle.registration_number }}</option> }
        </select>

        @if (vehicleId()) {
          <form class="mt-3 space-y-2" [formGroup]="uploadForm" (ngSubmit)="upload()">
            <select class="ff-input" formControlName="document_type">
              @for (option of ['insurance', 'fitness', 'permit', 'pollution', 'registration', 'service', 'other']; track option) { <option [value]="option">{{ option }}</option> }
            </select>
            <input type="date" class="ff-input" formControlName="expires_at" />
            <input type="file" class="ff-input !py-1.5" accept=".pdf,.png,.jpg,.jpeg,.webp" (change)="onFile($event)" />
            <button class="ff-btn-primary w-full" type="submit" [disabled]="uploading()">Upload document</button>
          </form>
          <div class="mt-3 divide-y divide-slate-100">
            @for (document of documents(); track document.id) {
              <div class="flex items-center justify-between py-2">
                <div>
                  <p class="text-xs font-semibold capitalize">{{ document.document_type }}</p>
                  <p class="text-[10px] text-slate-400">{{ document.file_name }}</p>
                </div>
                <button class="ff-btn-ghost !px-2 !py-1" type="button" (click)="download(document)"><span class="material-symbols-outlined !text-[18px]">download</span></button>
              </div>
            } @empty {
              <p class="py-3 text-center text-xs text-slate-400">No documents for this vehicle</p>
            }
          </div>
        } @else {
          <app-empty-state class="mt-3 block" title="Select a vehicle" message="Choose a vehicle to view or upload its documents." icon="description" />
        }
      </div>
    </div>
  `,
})
export class DocumentsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly downloads = inject(DownloadService);
  private readonly fb = inject(FormBuilder);

  @ViewChild('cellTemplate') cellTemplate!: TemplateRef<never>;

  readonly rows = signal<ExpiringDocument[]>([]);
  readonly vehicles = signal<Vehicle[]>([]);
  readonly documents = signal<VehicleDocument[]>([]);
  readonly withinDays = signal(30);
  readonly vehicleId = signal('');
  readonly loading = signal(false);
  readonly uploading = signal(false);
  private selectedFile: File | null = null;

  readonly columns: TableColumn[] = [
    { key: 'registration_number', label: 'Vehicle' },
    { key: 'document', label: 'Document' },
    { key: 'expires_on', label: 'Expires on' },
    { key: 'days_left', label: 'Days left', align: 'right' },
  ];

  readonly uploadForm = this.fb.nonNullable.group({ document_type: ['insurance'], expires_at: [''] });

  ngOnInit(): void {
    this.load();
    this.api.get<{ items: Vehicle[] }>('/vehicles', { page_size: 100 }).subscribe({
      next: (page) => this.vehicles.set(page.items),
      error: () => undefined,
    });
  }

  load(): void {
    this.loading.set(true);
    this.api.get<ExpiringDocument[]>('/vehicles/expiring-documents', { within_days: this.withinDays() }).subscribe({
      next: (rows) => {
        this.rows.set(rows);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error);
      },
    });
  }

  loadDocuments(): void {
    if (!this.vehicleId()) {
      this.documents.set([]);
      return;
    }
    this.api.get<VehicleDocument[]>(`/vehicles/${this.vehicleId()}/documents`).subscribe({ next: (documents) => this.documents.set(documents) });
  }

  onFile(event: Event): void {
    this.selectedFile = (event.target as HTMLInputElement).files?.[0] ?? null;
  }

  upload(): void {
    if (!this.selectedFile) {
      this.toast.error('Choose a file first');
      return;
    }
    const form = new FormData();
    form.append('file', this.selectedFile);
    form.append('document_type', this.uploadForm.controls.document_type.value);
    if (this.uploadForm.controls.expires_at.value) form.append('expires_at', this.uploadForm.controls.expires_at.value);
    this.uploading.set(true);
    this.api.upload(`/vehicles/${this.vehicleId()}/documents`, form).subscribe({
      next: () => {
        this.uploading.set(false);
        this.toast.success('Document uploaded');
        this.loadDocuments();
        this.load();
      },
      error: (error) => {
        this.uploading.set(false);
        this.toast.apiError(error);
      },
    });
  }

  download(document: VehicleDocument): void {
    this.downloads.download(`/vehicles/documents/${document.id}/download`, document.file_name);
  }
}
