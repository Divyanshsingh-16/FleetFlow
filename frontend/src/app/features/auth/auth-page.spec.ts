import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, Router } from '@angular/router';
import { of } from 'rxjs';
import { AuthPageComponent } from './auth-page';
import { AuthService } from '../../core/auth.service';
import { ToastService } from '../../core/toast.service';

describe('AuthPageComponent (login form validation)', () => {
  const auth = { login: vi.fn(() => of({})), registerCompany: vi.fn(), forgotPassword: vi.fn(), resetPassword: vi.fn(), activate: vi.fn(), homeRoute: vi.fn(() => '/dashboard') };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        { provide: Router, useValue: { navigateByUrl: () => Promise.resolve(true), navigate: () => Promise.resolve(true) } },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { data: { mode: 'login' }, queryParamMap: convertToParamMap({}) } },
        },
        { provide: AuthService, useValue: auth },
        { provide: ToastService, useValue: { success: vi.fn(), error: vi.fn(), info: vi.fn() } },
      ],
    });
  });

  it('rejects an invalid email and short-circuits submit', () => {
    const fixture = TestBed.createComponent(AuthPageComponent);
    const component = fixture.componentInstance;
    component.form.patchValue({ email: 'not-an-email', password: 'x' });
    expect(component.form.controls.email.invalid).toBe(true);
    component.submit();
    expect(auth.login).not.toHaveBeenCalled();
  });

  it('accepts a valid email/password pair', () => {
    const fixture = TestBed.createComponent(AuthPageComponent);
    const component = fixture.componentInstance;
    component.form.patchValue({ email: 'admin@acme.test', password: 'Password123' });
    expect(component.form.valid).toBe(true);
    component.submit();
    expect(auth.login).toHaveBeenCalledWith('admin@acme.test', 'Password123');
  });
});
