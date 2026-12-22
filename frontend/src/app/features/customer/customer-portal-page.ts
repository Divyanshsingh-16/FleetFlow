import { DatePipe } from '@angular/common';
import { Component, OnInit, TemplateRef, ViewChild, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { Page, Shipment } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { EmptyStateComponent } from '../../shared/empty-state';
import { PageHeaderComponent } from '../../shared/page-header';
import { StatusBadgeComponent } from '../../shared/status-badge';

@Component({
  selector: 'app-customer-portal-page',
  imports: [ReactiveFormsModule, MatDialogModule, RouterLink, DatePipe, PageHeaderComponent, StatusBadgeComponent, EmptyStateComponent],
  template: `
    <app-page-header title="My Shipments" subtitle="Track your deliveries and submit new shipment requests.">
      <button class="ff-btn-primary" type="button" (click)="openRequest()"><span class="material-symbols-outlined !text-[18px]">add_box</span> Request shipment</button>
    </app-page-header>

    <div class="ff-card overflow-hidden">
      <table class="ff-table">
        <thead><tr><th>Shipment</th><th>Pickup</th><th>Delivery</th><th>Status</th><th>Expected</th><th></th></tr></thead>
        <tbody>
          @for (shipment of rows(); track shipment.id) {
            <tr>
              <td class="font-semibold">{{ shipment.shipment_number }}</td>
              <td class="max-w-[220px] truncate text-xs">{{ shipment.pickup_address }}</td>
              <td class="max-w-[220px] truncate text-xs">{{ shipment.delivery_address }}</td>
              <td><app-status-badge [status]="shipment.status" /></td>
              <td class="text-xs text-slate-500">{{ shipment.expected_delivery_at | date: 'mediumDate' }}</td>
              <td class="text-right"><a class="ff-btn-ghost !px-2 !py-1" [routerLink]="['/shipments', shipment.id]"><span class="material-symbols-outlined !text-[18px]">arrow_forward</span></a></td>
            </tr>
          } @empty {
            <tr><td colspan="6"><app-empty-state title="No shipments yet" message="Request a shipment and it will appear here once your logistics provider processes it." icon="inventory_2" /></td></tr>
          }
        </tbody>
      </table>
    </div>

    <ng-template #requestForm>
      <div class="p-5">
        <h2 class="text-lg font-bold text-slate-900">Request a shipment</h2>
        <form class="mt-3 grid gap-3 sm:grid-cols-2" [formGroup]="form" (ngSubmit)="submitRequest()">
          <div class="sm:col-span-2"><label class="ff-label">Pickup address</label><input class="ff-input" formControlName="pickup_address" /></div>
          <div class="sm:col-span-2"><label class="ff-label">Delivery address</label><input class="ff-input" formControlName="delivery_address" /></div>
          <div><label class="ff-label">Cargo description</label><input class="ff-input" formControlName="cargo_description" /></div>
          <div><label class="ff-label">Weight (kg)</label><input type="number" class="ff-input" formControlName="cargo_weight" /></div>
          <div>
            <label class="ff-label">Priority</label>
            <select class="ff-input" formControlName="priority">
              @for (option of ['low', 'normal', 'high', 'urgent']; track option) { <option [value]="option">{{ option }}</option> }
            </select>
          </div>
          <div><label class="ff-label">Expected pickup</label><input type="datetime-local" class="ff-input" formControlName="expected_pickup_at" /></div>
          <div class="sm:col-span-2"><label class="ff-label">Special instructions</label><textarea class="ff-input" rows="2" formControlName="special_instructions"></textarea></div>
          <div class="flex justify-end gap-2 sm:col-span-2">
            <button class="ff-btn-secondary" type="button" (click)="closeDialog()">Cancel</button>
            <button class="ff-btn-primary" type="submit" [disabled]="saving()">Submit request</button>
          </div>
        </form>
      </div>
    </ng-template>
  `,
})
export class CustomerPortalPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly dialog = inject(MatDialog);
  private readonly fb = inject(FormBuilder);

  @ViewChild('requestForm') requestTemplate!: TemplateRef<unknown>;

  readonly rows = signal<Shipment[]>([]);
  readonly saving = signal(false);

  readonly form = this.fb.nonNullable.group({
    pickup_address: ['', Validators.required],
    delivery_address: ['', Validators.required],
    cargo_description: [''],
    cargo_weight: [0],
    priority: ['normal'],
    expected_pickup_at: [''],
    special_instructions: [''],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.api.get<Page<Shipment>>('/shipments', { page_size: 100 }).subscribe({
      next: (page) => this.rows.set(page.items),
      error: (error) => this.toast.apiError(error, 'Could not load your shipments'),
    });
  }

  openRequest(): void {
    this.form.reset({ priority: 'normal', cargo_weight: 0 });
    this.dialog.open(this.requestTemplate, { width: '620px', maxWidth: '95vw' });
  }

  submitRequest(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const value = this.form.getRawValue() as Record<string, unknown>;
    if (!value['expected_pickup_at']) value['expected_pickup_at'] = null;
    this.api.post('/shipments/portal/requests', value).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialog.closeAll();
        this.toast.success('Shipment request submitted');
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not submit request');
      },
    });
  }

  closeDialog(): void {
    this.dialog.closeAll();
  }
}
