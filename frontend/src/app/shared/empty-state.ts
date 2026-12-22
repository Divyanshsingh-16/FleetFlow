import { Component, input } from '@angular/core';

@Component({
  selector: 'app-empty-state',
  template: `
    <div class="flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      <span class="material-symbols-outlined !text-[40px] text-slate-300">{{ icon() }}</span>
      <p class="text-sm font-semibold text-slate-700">{{ title() }}</p>
      @if (message()) {
        <p class="max-w-md text-xs text-slate-500">{{ message() }}</p>
      }
      <ng-content />
    </div>
  `,
})
export class EmptyStateComponent {
  title = input('Nothing here yet');
  message = input('');
  icon = input('inbox');
}
