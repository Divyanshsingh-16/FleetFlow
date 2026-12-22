import { Injectable, inject, signal } from '@angular/core';
import { ApiService } from './api.service';
import { Customer, Driver, Page, Vehicle } from './models';

/** Lightweight cache for select options shared across feature pages. */
@Injectable({ providedIn: 'root' })
export class ReferenceDataService {
  private readonly api = inject(ApiService);
  readonly vehicles = signal<Vehicle[]>([]);
  readonly drivers = signal<Driver[]>([]);
  readonly customers = signal<Customer[]>([]);
  private loaded = false;

  load(force = false): void {
    if (this.loaded && !force) return;
    this.loaded = true;
    this.api.get<Page<Vehicle>>('/vehicles', { page_size: 100 }).subscribe({ next: (page) => this.vehicles.set(page.items), error: () => undefined });
    this.api.get<Page<Driver>>('/drivers', { page_size: 100 }).subscribe({ next: (page) => this.drivers.set(page.items), error: () => undefined });
    this.api.get<Page<Customer>>('/customers', { page_size: 100 }).subscribe({ next: (page) => this.customers.set(page.items), error: () => undefined });
  }
}
