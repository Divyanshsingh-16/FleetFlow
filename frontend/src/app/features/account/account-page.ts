import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { AuthService } from '../../core/auth.service';
import { ToastService } from '../../core/toast.service';
import { PageHeaderComponent } from '../../shared/page-header';

@Component({
  selector: 'app-account-page',
  imports: [ReactiveFormsModule, PageHeaderComponent],
  template: `
    <app-page-header title="Account" subtitle="Your profile and password settings." />
    <div class="grid gap-4 lg:grid-cols-2">
      <div class="ff-card p-5">
        <h2 class="text-sm font-bold text-slate-800">Profile</h2>
        <dl class="mt-3 space-y-2 text-sm">
          <div class="flex justify-between"><dt class="text-slate-500">Name</dt><dd class="font-medium">{{ auth.me()?.user.full_name }}</dd></div>
          <div class="flex justify-between"><dt class="text-slate-500">Email</dt><dd class="font-medium">{{ auth.me()?.user.email }}</dd></div>
          <div class="flex justify-between"><dt class="text-slate-500">Company</dt><dd class="font-medium">{{ auth.activeCompany()?.name }}</dd></div>
          <div class="flex justify-between"><dt class="text-slate-500">Roles</dt><dd class="font-medium">{{ auth.roles().join(', ') }}</dd></div>
        </dl>
      </div>
      <div class="ff-card p-5">
        <h2 class="text-sm font-bold text-slate-800">Change password</h2>
        <form class="mt-3 space-y-3" [formGroup]="form" (ngSubmit)="submit()">
          <div>
            <label class="ff-label" for="current">Current password</label>
            <input id="current" type="password" class="ff-input" formControlName="current" autocomplete="current-password" />
          </div>
          <div>
            <label class="ff-label" for="next">New password</label>
            <input id="next" type="password" class="ff-input" formControlName="next" autocomplete="new-password" />
            <p class="mt-1 text-[10px] text-slate-400">At least 8 characters, with a letter and a number.</p>
          </div>
          @if (error()) { <p class="text-xs text-red-600">{{ error() }}</p> }
          <button class="ff-btn-primary" type="submit" [disabled]="loading() || form.invalid">Update password</button>
        </form>
      </div>
    </div>
  `,
})
export class AccountPageComponent {
  readonly auth = inject(AuthService);
  private readonly fb = inject(FormBuilder);
  private readonly toast = inject(ToastService);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly form = this.fb.nonNullable.group({
    current: ['', Validators.required],
    next: ['', [Validators.required, Validators.minLength(8)]],
  });

  submit(): void {
    if (this.form.invalid) return;
    this.loading.set(true);
    this.error.set(null);
    const { current, next } = this.form.getRawValue();
    this.auth.changePassword(current, next).subscribe({
      next: (result) => {
        this.loading.set(false);
        this.toast.success(result.message);
        this.auth.forceLogout();
      },
      error: (error) => {
        this.loading.set(false);
        this.error.set(error?.error?.error?.message ?? 'Could not change password');
      },
    });
  }
}
