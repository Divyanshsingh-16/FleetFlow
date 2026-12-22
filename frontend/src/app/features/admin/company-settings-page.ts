import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Company } from '../../core/models';
import { ToastService } from '../../core/toast.service';
import { PageHeaderComponent } from '../../shared/page-header';

@Component({
  selector: 'app-company-settings-page',
  imports: [ReactiveFormsModule, PageHeaderComponent],
  templateUrl: './company-settings-page.html',
})
export class CompanySettingsPageComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly toast = inject(ToastService);
  private readonly fb = inject(FormBuilder);
  readonly auth = inject(AuthService);

  readonly company = signal<Company | null>(null);
  readonly saving = signal(false);
  readonly preferences = signal<Record<string, boolean>>({});
  readonly eventTypes = ['trip_assigned', 'shipment_assigned', 'shipment_delivered', 'shipment_failed_delivery', 'maintenance_due', 'document_expiring', 'geofence_enter', 'geofence_exit', 'overspeed', 'device_offline'];

  readonly form = this.fb.nonNullable.group({
    name: ['', Validators.required],
    timezone: ['UTC'],
    currency: ['USD', [Validators.minLength(3), Validators.maxLength(3)]],
    contact_email: [''],
    contact_phone: [''],
    address: [''],
    overspeed_kmh: [100],
  });

  ngOnInit(): void {
    this.load();
    this.loadPreferences();
  }

  load(): void {
    this.api.get<Company>('/companies/current').subscribe({
      next: (company) => {
        this.company.set(company);
        this.form.reset({
          name: company.name,
          timezone: company.timezone,
          currency: company.currency,
          contact_email: company.contact_email ?? '',
          contact_phone: company.contact_phone ?? '',
          address: company.address ?? '',
          overspeed_kmh: Number((company.settings as Record<string, unknown>)?.['overspeed_kmh'] ?? 100),
        });
      },
      error: (error) => this.toast.apiError(error, 'Could not load company settings'),
    });
  }

  loadPreferences(): void {
    this.api.get<{ event_type: string; enabled: boolean }[]>('/notifications/preferences').subscribe({
      next: (rows) => {
        const map: Record<string, boolean> = {};
        rows.filter((row) => (row as { channel?: string }).channel !== 'email').forEach((row) => (map[row.event_type] = row.enabled));
        this.preferences.set(map);
      },
      error: () => undefined,
    });
  }

  save(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const value = this.form.getRawValue();
    const payload = {
      name: value.name,
      timezone: value.timezone,
      currency: value.currency.toUpperCase(),
      contact_email: value.contact_email || null,
      contact_phone: value.contact_phone || null,
      address: value.address || null,
      settings: { overspeed_kmh: value.overspeed_kmh },
    };
    this.api.patch<Company>('/companies/current', payload).subscribe({
      next: (company) => {
        this.saving.set(false);
        this.company.set(company);
        this.toast.success('Company settings saved');
      },
      error: (error) => {
        this.saving.set(false);
        this.toast.apiError(error, 'Could not save settings');
      },
    });
  }

  togglePreference(eventType: string): void {
    const next = !(this.preferences()[eventType] ?? true);
    this.preferences.set({ ...this.preferences(), [eventType]: next });
    this.api.put('/notifications/preferences', { event_type: eventType, channel: 'in_app', enabled: next }).subscribe({
      next: () => this.toast.info(`${eventType.replaceAll('_', ' ')} notifications ${next ? 'enabled' : 'disabled'}`),
      error: (error) => this.toast.apiError(error),
    });
  }

  isEnabled(eventType: string): boolean {
    return this.preferences()[eventType] ?? true;
  }
}
