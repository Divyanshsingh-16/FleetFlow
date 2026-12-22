import { Component, input } from '@angular/core';

@Component({
  selector: 'app-stat-card',
  template: `
    <div class="ff-card p-5">
      <div class="flex items-start justify-between gap-3">
        <div>
          <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">{{ label() }}</p>
          <p class="mt-2 text-2xl font-bold text-slate-900">{{ loading() ? '–' : value() }}</p>
          @if (hint()) {
            <p class="mt-1 text-xs text-slate-500">{{ hint() }}</p>
          }
        </div>
        <span class="flex h-10 w-10 items-center justify-center rounded-lg" [class]="iconClasses()">
          <span class="material-symbols-outlined !text-[22px]">{{ icon() }}</span>
        </span>
      </div>
    </div>
  `,
})
export class StatCardComponent {
  label = input.required<string>();
  value = input.required<string | number>();
  icon = input<string>('insights');
  hint = input<string>('');
  tone = input<'default' | 'success' | 'warning' | 'danger' | 'info'>('default');
  loading = input(false);

  iconClasses(): string {
    switch (this.tone()) {
      case 'success':
        return 'bg-emerald-50 text-emerald-600';
      case 'warning':
        return 'bg-amber-50 text-amber-600';
      case 'danger':
        return 'bg-red-50 text-red-600';
      case 'info':
        return 'bg-blue-50 text-blue-600';
      default:
        return 'bg-navy-50 text-navy-700';
    }
  }
}
