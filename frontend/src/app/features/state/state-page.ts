import { Component, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

@Component({
  selector: 'app-state-page',
  imports: [RouterLink],
  template: `
    <div class="flex min-h-[70vh] flex-col items-center justify-center gap-3 px-6 text-center">
      <span class="material-symbols-outlined !text-[56px] text-slate-300">{{ code() === 403 ? 'lock' : 'explore_off' }}</span>
      <p class="text-5xl font-extrabold tracking-tight text-navy-900">{{ code() }}</p>
      <h1 class="text-lg font-bold text-slate-800">{{ title() }}</h1>
      <p class="max-w-md text-sm text-slate-500">{{ message() }}</p>
      <div class="mt-2 flex gap-2">
        <a class="ff-btn-primary" routerLink="/dashboard">Back to dashboard</a>
        <a class="ff-btn-secondary" routerLink="/login">Sign in</a>
      </div>
    </div>
  `,
})
export class StatePageComponent {
  private readonly route = inject(ActivatedRoute);
  readonly code = (): number => (this.route.snapshot.data['code'] as number) ?? 404;
  readonly title = (): string => (this.route.snapshot.data['title'] as string) ?? 'Page not found';
  readonly message = (): string =>
    (this.route.snapshot.data['message'] as string) ?? 'The page you are looking for does not exist or has moved.';
}
