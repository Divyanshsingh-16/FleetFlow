import { DecimalPipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ConfirmService } from '../../core/confirm.service';
import { DownloadService } from '../../core/download.service';
import { Vehicle, VehicleDocument } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';

interface VehicleHistory {
  vehicle: Vehicle;
  trips: Record<string, unknown>[];
  maintenance: Record<string, unknown>[];
}

@Component({
  selector: 'app-vehicle-detail-page',
  imports: [ReactiveFormsModule, RouterLink, DecimalPipe, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  templateUrl: './vehicle-detail-page.html',
})
export class VehicleDetailPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly downloads = inject(DownloadService);
  private readonly fb = inject(FormBuilder);

  readonly id = this.route.snapshot.paramMap.get('id')!;
  readonly vehicle = signal<Vehicle | null>(null);
  readonly history = signal<VehicleHistory | null>(null);
  readonly documents = signal<VehicleDocument[]>([]);
  readonly loading = signal(true);
  readonly uploading = signal(false);
  readonly selectedFile = signal<File | null>(null);
  readonly today = new Date().toISOString().slice(0, 10);

  readonly uploadForm = this.fb.nonNullable.group({
    document_type: ['insurance', Validators.required],
    expires_at: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.get<Vehicle>(`/vehicles/${this.id}`).subscribe({
      next: (vehicle) => this.vehicle.set(vehicle),
      error: (error) => this.toast.apiError(error, 'Could not load vehicle'),
    });
    this.api.get<VehicleHistory>(`/vehicles/${this.id}/history`).subscribe({
      next: (history) => {
        this.history.set(history);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load vehicle history');
      },
    });
    this.loadDocuments();
  }

  loadDocuments(): void {
    this.api.get<VehicleDocument[]>(`/vehicles/${this.id}/documents`).subscribe({
      next: (documents) => this.documents.set(documents),
      error: () => undefined,
    });
  }

  onFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile.set(input.files?.[0] ?? null);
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
    this.api.upload(`/vehicles/${this.id}/documents`, form).subscribe({
      next: () => {
        this.uploading.set(false);
        this.toast.success('Document uploaded');
        this.selectedFile.set(null);
        this.uploadForm.reset({ document_type: 'insurance', expires_at: '' });
        this.loadDocuments();
      },
      error: (error) => {
        this.uploading.set(false);
        this.toast.apiError(error, 'Could not upload document');
      },
    });
  }

  download(document: VehicleDocument): void {
    this.downloads.download(`/vehicles/documents/${document.id}/download`, document.file_name);
  }

  remove(document: VehicleDocument): void {
    this.confirm
      .confirm({ title: 'Delete document', message: `Delete ${document.file_name}?`, confirmLabel: 'Delete', danger: true })
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.api.delete(`/vehicles/documents/${document.id}`).subscribe({
          next: () => {
            this.toast.success('Document deleted');
            this.loadDocuments();
          },
          error: (error) => this.toast.apiError(error, 'Could not delete document'),
        });
      });
  }

  expiryTone(value?: string | null): string {
    if (!value) return 'text-slate-400';
    return value < this.today ? 'text-red-600 font-semibold' : 'text-slate-700';
  }
}
