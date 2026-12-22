import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { ToastService } from '../../core/toast.service';
import { environment } from '../../../environments/environment';

type AuthMode = 'login' | 'register' | 'forgot' | 'reset' | 'activate';

@Component({
  selector: 'app-auth-page',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './auth-page.html',
})
export class AuthPageComponent {
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  readonly auth = inject(AuthService);

  readonly mode = (this.route.snapshot.data['mode'] ?? 'login') as AuthMode;
  readonly isDev = !environment.production;
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly info = signal<string | null>(null);
  readonly year = new Date().getFullYear();

  readonly form = this.fb.nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.minLength(1)]],
    full_name: [''],
    phone: [''],
    company_name: [''],
    token: [this.route.snapshot.queryParamMap.get('token') ?? ''],
  });

  constructor() {
    if (this.mode === 'register') {
      this.form.controls.password.addValidators([Validators.required, Validators.minLength(8)]);
      this.form.controls.full_name.addValidators([Validators.required]);
      this.form.controls.company_name.addValidators([Validators.required]);
    }
    if (this.mode === 'login') {
      this.form.controls.password.addValidators([Validators.required]);
    }
    if (this.mode === 'reset' || this.mode === 'activate') {
      this.form.controls.password.addValidators([Validators.required, Validators.minLength(8)]);
      this.form.controls.token.addValidators([Validators.required]);
    }
    this.form.updateValueAndValidity();
  }

  get heading(): string {
    return {
      login: 'Sign in to FleetFlow',
      register: 'Start your fleet workspace',
      forgot: 'Reset your password',
      reset: 'Choose a new password',
      activate: 'Activate your account',
    }[this.mode];
  }

  get subheading(): string {
    return {
      login: 'Run your fleet, dispatch and deliveries from one place.',
      register: 'Create a company workspace and the first administrator account.',
      forgot: 'Enter your email and we will send a reset link when email delivery is configured.',
      reset: 'Paste the reset token you received and pick a strong password.',
      activate: 'Set a password to activate the account your administrator invited.',
    }[this.mode];
  }

  submit(): void {
    this.form.markAllAsTouched();
    if (this.mode === 'forgot') {
      this.form.controls.email.markAsTouched();
      if (this.form.controls.email.invalid) return;
    } else if (this.form.invalid) {
      return;
    }
    this.loading.set(true);
    this.error.set(null);
    this.info.set(null);
    const value = this.form.getRawValue();

    const onError = (error: unknown) => {
      this.loading.set(false);
      this.error.set(
        (error as { error?: { error?: { message?: string } } })?.error?.error?.message ?? 'Unable to complete the request.',
      );
    };

    switch (this.mode) {
      case 'login':
        this.auth.login(value.email, value.password).subscribe({
          next: () => {
            this.loading.set(false);
            const returnUrl = this.route.snapshot.queryParamMap.get('returnUrl') ?? this.auth.homeRoute();
            void this.router.navigateByUrl(returnUrl);
          },
          error: onError,
        });
        break;
      case 'register':
        this.auth
          .registerCompany({
            company_name: value.company_name,
            admin_full_name: value.full_name,
            email: value.email,
            password: value.password,
          })
          .subscribe({
            next: () => {
              this.loading.set(false);
              void this.router.navigateByUrl(this.auth.homeRoute());
            },
            error: onError,
          });
        break;
      case 'forgot':
        this.auth.forgotPassword(value.email).subscribe({
          next: (result) => {
            this.loading.set(false);
            this.info.set(result.message);
          },
          error: onError,
        });
        break;
      case 'reset':
        this.auth.resetPassword(value.token, value.password).subscribe({
          next: (result) => {
            this.loading.set(false);
            this.toast.success(result.message);
            void this.router.navigateByUrl('/login');
          },
          error: onError,
        });
        break;
      case 'activate':
        this.auth.activate(value.token, value.password).subscribe({
          next: (result) => {
            this.loading.set(false);
            this.toast.success(result.message);
            void this.router.navigateByUrl('/login');
          },
          error: onError,
        });
        break;
    }
  }
}
