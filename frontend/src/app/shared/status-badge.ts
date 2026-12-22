import { Component, input } from '@angular/core';

const TONES: Record<string, string> = {
  available: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  active: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  delivered: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  completed: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  approved: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  online: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  assigned: 'bg-blue-50 text-blue-700 ring-1 ring-blue-200',
  scheduled: 'bg-blue-50 text-blue-700 ring-1 ring-blue-200',
  confirmed: 'bg-blue-50 text-blue-700 ring-1 ring-blue-200',
  on_trip: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200',
  in_progress: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200',
  in_transit: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200',
  picked_up: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200',
  out_for_delivery: 'bg-violet-50 text-violet-700 ring-1 ring-violet-200',
  pending: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',
  draft: 'bg-slate-100 text-slate-600 ring-1 ring-slate-200',
  under_maintenance: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',
  on_hold: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',
  maintenance: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',
  off_duty: 'bg-amber-50 text-amber-700 ring-1 ring-amber-200',
  inactive: 'bg-slate-100 text-slate-500 ring-1 ring-slate-200',
  suspended: 'bg-red-50 text-red-700 ring-1 ring-red-200',
  cancelled: 'bg-red-50 text-red-700 ring-1 ring-red-200',
  failed_delivery: 'bg-red-50 text-red-700 ring-1 ring-red-200',
  rejected: 'bg-red-50 text-red-700 ring-1 ring-red-200',
  offline: 'bg-slate-100 text-slate-500 ring-1 ring-slate-200',
  simulator: 'bg-amber-50 text-amber-800 ring-1 ring-amber-300',
  device: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200',
  mobile: 'bg-sky-50 text-sky-700 ring-1 ring-sky-200',
};

@Component({
  selector: 'app-status-badge',
  template: `
    <span class="ff-chip" [class]="classes()">
      <span class="h-1.5 w-1.5 rounded-full bg-current opacity-70"></span>
      {{ label() }}
    </span>
  `,
})
export class StatusBadgeComponent {
  status = input.required<string>();

  classes(): string {
    return TONES[this.status()] ?? 'bg-slate-100 text-slate-600 ring-1 ring-slate-200';
  }

  label(): string {
    return this.status().replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase());
  }
}
