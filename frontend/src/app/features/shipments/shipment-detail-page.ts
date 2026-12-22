import { DatePipe, TitleCasePipe } from '@angular/common';
import { AfterViewInit, Component, ElementRef, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ConfirmService } from '../../core/confirm.service';
import { DownloadService } from '../../core/download.service';
import { DeliveryProof, Shipment, ShipmentTimeline } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { MapComponent } from '../../shared/map';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';
import { MapMarker } from '../../core/map-provider';

const TRANSITIONS: Record<string, string[]> = {
  draft: ['confirmed'],
  confirmed: ['on_hold'],
  assigned: ['picked_up', 'on_hold'],
  picked_up: ['in_transit', 'failed_delivery', 'on_hold'],
  in_transit: ['out_for_delivery', 'failed_delivery', 'on_hold'],
  out_for_delivery: ['failed_delivery', 'on_hold'],
  on_hold: ['confirmed'],
  failed_delivery: ['out_for_delivery', 'on_hold'],
};

@Component({
  selector: 'app-shipment-detail-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DatePipe, TitleCasePipe, MapComponent, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  templateUrl: './shipment-detail-page.html',
})
export class ShipmentDetailPageComponent implements OnInit, AfterViewInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);
  private readonly downloads = inject(DownloadService);
  readonly auth = inject(AuthService);

  @ViewChild('proofDialog') proofTemplate!: TemplateRef<unknown>;
  @ViewChild('signatureCanvas') signatureCanvas?: ElementRef<HTMLCanvasElement>;

  readonly id = this.route.snapshot.paramMap.get('id')!;
  readonly timeline = signal<ShipmentTimeline | null>(null);
  readonly proof = signal<DeliveryProof | null>(null);
  readonly loading = signal(true);
  readonly saving = signal(false);
  readonly selectedPhoto = signal<File | null>(null);
  private hasSignature = false;
  private drawing = false;

  readonly proofForm = this.fb.nonNullable.group({
    receiver_name: ['', Validators.required],
    receiver_phone: [''],
    notes: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  ngAfterViewInit(): void {
    // canvas is only present once the dialog template is instantiated; drawing binds on open.
  }

  load(): void {
    this.loading.set(true);
    this.api.get<ShipmentTimeline>(`/shipments/${this.id}/timeline`).subscribe({
      next: (timeline) => {
        this.timeline.set(timeline);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast.apiError(error, 'Could not load shipment');
      },
    });
    this.api.get<DeliveryProof>(`/shipments/${this.id}/delivery-proof`).subscribe({
      next: (proof) => this.proof.set(proof),
      error: () => this.proof.set(null),
    });
  }

  get shipment(): Shipment | null {
    return this.timeline()?.shipment ?? null;
  }

  nextStatuses(): string[] {
    const status = this.shipment?.status ?? '';
    return TRANSITIONS[status] ?? [];
  }

  canManage(): boolean {
    return this.auth.can('shipments:manage');
  }

  markers(): MapMarker[] {
    const s = this.shipment;
    if (!s) return [];
    const markers: MapMarker[] = [];
    if (s.pickup_latitude != null && s.pickup_longitude != null) {
      markers.push({ lat: s.pickup_latitude, lng: s.pickup_longitude, color: '#10b981', popup: `Pickup: ${s.pickup_address}` });
    }
    if (s.delivery_latitude != null && s.delivery_longitude != null) {
      markers.push({ lat: s.delivery_latitude, lng: s.delivery_longitude, color: '#2563eb', popup: `Delivery: ${s.delivery_address}` });
    }
    return markers;
  }

  routeLine(): { lat: number; lng: number }[] {
    return this.markers().map((m) => ({ lat: m.lat, lng: m.lng }));
  }

  advance(status: string): void {
    this.api.post(`/shipments/${this.id}/status`, { status }).subscribe({
      next: () => {
        this.toast.success(`Shipment moved to ${status.replaceAll('_', ' ')}`);
        this.load();
      },
      error: (error) => this.toast.apiError(error, 'Could not update shipment'),
    });
  }

  cancel(): void {
    this.confirm
      .confirm({ title: 'Cancel shipment', message: 'Cancel this shipment? This cannot be undone.', confirmLabel: 'Cancel shipment', danger: true })
      .subscribe((ok) => {
        if (!ok) return;
        this.api.post(`/shipments/${this.id}/cancel`, { status: 'cancelled', note: 'Cancelled by user' }).subscribe({
          next: () => {
            this.toast.success('Shipment cancelled');
            this.load();
          },
          error: (error) => this.toast.apiError(error),
        });
      });
  }

  openProof(): void {
    this.proofForm.reset({});
    this.selectedPhoto.set(null);
    this.hasSignature = false;
    this.dialog.open(this.proofTemplate, { width: '620px', maxWidth: '95vw' }).afterOpened().subscribe(() => {
      setTimeout(() => this.initCanvas());
    });
  }

  private initCanvas(): void {
    const canvas = this.signatureCanvas?.nativeElement;
    if (!canvas) return;
    canvas.width = canvas.offsetWidth;
    canvas.height = 160;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#0f2a4a';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    const pos = (event: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      return { x: event.clientX - rect.left, y: event.clientY - rect.top };
    };
    canvas.addEventListener('pointerdown', (event) => {
      this.drawing = true;
      this.hasSignature = true;
      const p = pos(event);
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
    });
    canvas.addEventListener('pointermove', (event) => {
      if (!this.drawing) return;
      const p = pos(event);
      ctx.lineTo(p.x, p.y);
      ctx.stroke();
    });
    canvas.addEventListener('pointerup', () => (this.drawing = false));
    canvas.addEventListener('pointerleave', () => (this.drawing = false));
  }

  clearSignature(): void {
    const canvas = this.signatureCanvas?.nativeElement;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    this.hasSignature = false;
  }

  onPhoto(event: Event): void {
    this.selectedPhoto.set((event.target as HTMLInputElement).files?.[0] ?? null);
  }

  submitProof(): void {
    if (this.proofForm.invalid) {
      this.proofForm.markAllAsTouched();
      return;
    }
    const signature = this.hasSignature ? this.signatureCanvas?.nativeElement.toDataURL('image/png') : null;
    if (!signature && !this.selectedPhoto()) {
      this.toast.error('Capture a photo or a receiver signature');
      return;
    }
    const form = new FormData();
    const value = this.proofForm.getRawValue();
    form.append('receiver_name', value.receiver_name);
    if (value.receiver_phone) form.append('receiver_phone', value.receiver_phone);
    if (value.notes) form.append('notes', value.notes);
    if (signature) form.append('signature_data_url', signature);
    const photo = this.selectedPhoto();
    if (photo) form.append('photo', photo);
    this.saving.set(true);
    this.api.upload(`/shipments/${this.id}/delivery-proof`, form).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Delivery completed with proof');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not capture delivery proof');
      },
    });
  }

  downloadProof(kind: 'signature' | 'photo'): void {
    const proof = this.proof();
    if (!proof) return;
    this.downloads.download(`/delivery-proofs/${proof.id}/${kind}`, `delivery-${kind}`);
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
