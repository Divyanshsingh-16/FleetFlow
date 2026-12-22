
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ConfirmService } from '../../core/confirm.service';
import { DownloadService } from '../../core/download.service';
import { Driver, DriverDocument } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';

interface DriverHistory {
  driver: Driver;
  trips: Record<string, unknown>[];
  documents: DriverDocument[];
}

@Component({
  selector: 'app-driver-detail-page',
  imports: [ReactiveFormsModule, RouterLink, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  template: `
    <div class="mb-2">
      <a routerLink="/drivers" class="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-800">
        <span class="material-symbols-outlined !text-[16px]">arrow_back</span> Back to drivers
      </a>
    </div>
    @if (driver(); as d) {
      <app-page-header [title]="d.full_name" [subtitle]="d.email || d.phone">
        <app-status-badge [status]="d.status" />
      </app-page-header>
      <div class="grid gap-4 xl:grid-cols-3">
        <div class="ff-card p-5">
          <h2 class="text-sm font-bold text-slate-800">Profile</h2>
          <dl class="mt-3 space-y-2 text-sm">
            <div class="flex justify-between"><dt class="text-slate-500">Phone</dt><dd class="font-medium">{{ d.phone }}</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">License</dt><dd class="font-medium">{{ d.license_number }} ({{ d.license_type }})</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">License expiry</dt><dd class="font-medium">{{ d.license_expiry || '–' }}</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">Joined</dt><dd class="font-medium">{{ d.joined_on || '–' }}</dd></div>
            <div class="flex justify-between"><dt class="text-slate-500">Emergency</dt><dd class="font-medium">{{ d.emergency_contact || '–' }}</dd></div>
          </dl>
          @if (d.address) { <p class="mt-3 rounded bg-slate-50 p-2 text-xs text-slate-500">{{ d.address }}</p> }
        </div>
        <div class="ff-card p-5 xl:col-span-2">
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-bold text-slate-800">Documents</h2>
            <span class="text-xs text-slate-400">{{ documents().length }} files</span>
          </div>
          <form class="mt-3 grid gap-2 sm:grid-cols-[1fr_1fr_auto]" [formGroup]="uploadForm" (ngSubmit)="upload()">
            <select class="ff-input" formControlName="document_type">
              @for (option of ['license', 'identity', 'medical', 'training', 'other']; track option) { <option [value]="option">{{ option }}</option> }
            </select>
            <input type="date" class="ff-input" formControlName="expires_at" />
            <div class="flex gap-2">
              <input type="file" class="hidden" #fileInput (change)="onFile($event)" />
              <button class="ff-btn-secondary" type="button" (click)="fileInput.click()">{{ selectedFile()?.name || 'Choose file' }}</button>
              <button class="ff-btn-primary" type="submit" [disabled]="uploading()">Upload</button>
            </div>
          </form>
          <div class="mt-3 divide-y divide-slate-100">
            @for (document of documents(); track document.id) {
              <div class="flex items-center justify-between py-2">
                <div>
                  <p class="text-xs font-semibold capitalize text-slate-700">{{ document.document_type }}</p>
                  <p class="text-[11px] text-slate-400">{{ document.file_name }} · {{ document.expires_at || 'no expiry' }}</p>
                </div>
                <div class="flex gap-1">
                  <button class="ff-btn-ghost !px-2 !py-1" type="button" (click)="download(document)"><span class="material-symbols-outlined !text-[18px]">download</span></button>
                  <button class="ff-btn-ghost !px-2 !py-1 !text-red-600" type="button" (click)="remove(document)"><span class="material-symbols-outlined !text-[18px]">delete</span></button>
                </div>
              </div>
            } @empty {
              <app-empty-state title="No documents" message="Upload license or identity documents." icon="description" />
            }
          </div>
        </div>
      </div>
      <div class="mt-4 ff-card overflow-hidden">
        <div class="ff-card-header"><h2 class="text-sm font-bold text-slate-800">Activity timeline</h2></div>
        <div class="divide-y divide-slate-100">
          @for (trip of history()?.trips ?? []; track $any(trip)['id']) {
            <a class="flex items-center justify-between px-4 py-3 hover:bg-slate-50" [routerLink]="['/trips', $any(trip)['id']]">
              <div>
                <p class="text-xs font-semibold text-slate-800">{{ $any(trip)['trip_number'] }} → {{ $any(trip)['destination'] }}</p>
                <p class="text-[11px] text-slate-400">{{ $any(trip)['actual_start'] || 'not started' }} · {{ $any(trip)['distance_km'] || 0 }} km</p>
              </div>
              <app-status-badge [status]="$any(trip)['status']" />
            </a>
          } @empty {
            <app-empty-state title="No trips yet" icon="route" />
          }
        </div>
      </div>
    } @else {
      <div class="flex h-64 items-center justify-center text-sm text-slate-400">Loading driver…</div>
    }
  `,
})
export class DriverDetailPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly downloads = inject(DownloadService);
  private readonly fb = inject(FormBuilder);

  readonly id = this.route.snapshot.paramMap.get('id')!;
  readonly driver = signal<Driver | null>(null);
  readonly history = signal<DriverHistory | null>(null);
  readonly documents = signal<DriverDocument[]>([]);
  readonly selectedFile = signal<File | null>(null);
  readonly uploading = signal(false);
  readonly uploadForm = this.fb.nonNullable.group({ document_type: ['license'], expires_at: [''] });

  ngOnInit(): void {
    this.api.get<Driver>(`/drivers/${this.id}`).subscribe({
      next: (driver) => this.driver.set(driver),
      error: (error) => this.toast.apiError(error, 'Could not load driver'),
    });
    this.loadHistory();
    this.loadDocuments();
  }

  loadHistory(): void {
    this.api.get<DriverHistory>(`/drivers/${this.id}/history`).subscribe({ next: (history) => this.history.set(history) });
  }

  loadDocuments(): void {
    this.api.get<DriverDocument[]>(`/drivers/${this.id}/documents`).subscribe({ next: (documents) => this.documents.set(documents) });
  }

  onFile(event: Event): void {
    this.selectedFile.set((event.target as HTMLInputElement).files?.[0] ?? null);
  }

  upload(): void {
    const file = this.selectedFile();
    if (!file) {
      this.toast.error('Choose a file to upload');
      return;
    }
    const form = new FormData();
    form.append('file', file);
    form.append('document_type', this.uploadForm.controls.document_type.value);
    if (this.uploadForm.controls.expires_at.value) form.append('expires_at', this.uploadForm.controls.expires_at.value);
    this.uploading.set(true);
    this.api.upload(`/drivers/${this.id}/documents`, form).subscribe({
      next: () => {
        this.uploading.set(false);
        this.toast.success('Document uploaded');
        this.selectedFile.set(null);
        this.loadDocuments();
      },
      error: (error) => {
        this.uploading.set(false);
        this.toast.apiError(error, 'Upload failed');
      },
    });
  }

  download(document: DriverDocument): void {
    this.downloads.download(`/drivers/documents/${document.id}/download`, document.file_name);
  }

  remove(document: DriverDocument): void {
    this.confirm.confirm({ title: 'Delete document', message: `Delete ${document.file_name}?`, confirmLabel: 'Delete', danger: true }).subscribe((confirmed) => {
      if (!confirmed) return;
      this.api.delete(`/drivers/documents/${document.id}`).subscribe({
        next: () => {
          this.toast.success('Document deleted');
          this.loadDocuments();
        },
        error: (error) => this.toast.apiError(error),
      });
    });
  }
}
