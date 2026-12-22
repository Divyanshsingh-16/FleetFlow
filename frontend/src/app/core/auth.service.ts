import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, switchMap, tap, throwError } from 'rxjs';
import { ApiService } from './api.service';
import { Company, Me, MembershipSummary, TokenPair } from './models';

const TOKEN_KEY = 'ff_access_token';
const COMPANY_KEY = 'ff_company_id';

export interface RegisterCompanyPayload {
  company_name: string;
  admin_full_name: string;
  email: string;
  password: string;
  phone?: string;
  currency?: string;
  timezone?: string;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  private readonly _token = signal<string | null>(sessionStorage.getItem(TOKEN_KEY));
  private readonly _me = signal<Me | null>(null);
  private readonly _companyId = signal<string | null>(localStorage.getItem(COMPANY_KEY));
  private refreshInFlight$: Observable<string> | null = null;

  readonly me = this._me.asReadonly();
  readonly token = this._token.asReadonly();
  readonly activeCompanyId = this._companyId.asReadonly();
  readonly activeCompany = computed<Company | null>(() => {
    const me = this._me();
    if (!me) return null;
    const id = this._companyId();
    const match = me.memberships.find((m) => m.company.id === id);
    return (match ?? me.memberships[0])?.company ?? null;
  });
  readonly memberships = computed<MembershipSummary[]>(() => this._me()?.memberships ?? []);
  readonly roles = computed(() => this._me()?.roles ?? []);
  readonly permissionSet = computed(() => new Set(this._me()?.permissions ?? []));
  readonly isSuperadmin = computed(() => this._me()?.user.is_superadmin ?? false);
  readonly isAuthenticated = computed(() => !!this._token());

  can(permission: string): boolean {
    return this.isSuperadmin() || this.permissionSet().has(permission);
  }

  canAny(permissions: string[]): boolean {
    return permissions.length === 0 || permissions.some((p) => this.can(p));
  }

  hasRole(...roles: string[]): boolean {
    return this.isSuperadmin() || roles.some((r) => this.roles().includes(r));
  }

  /** First route this user is allowed to work in. */
  homeRoute(): string {
    if (this.can('analytics:read')) return '/dashboard';
    if (this.can('trips:read_own')) return '/driver/trips';
    if (this.can('shipments:read_own')) return '/customer/shipments';
    return '/account';
  }

  private storeTokens(pair: TokenPair): void {
    this._token.set(pair.access_token);
    sessionStorage.setItem(TOKEN_KEY, pair.access_token);
    if (pair.company_id) {
      this._companyId.set(pair.company_id);
      localStorage.setItem(COMPANY_KEY, pair.company_id);
    }
  }

  clearSession(): void {
    this._token.set(null);
    this._me.set(null);
    this._companyId.set(null);
    sessionStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(COMPANY_KEY);
  }

  login(email: string, password: string): Observable<Me> {
    return this.api.post<TokenPair>('/auth/login', { email, password }).pipe(
      tap((pair) => this.storeTokens(pair)),
      switchMap(() => this.loadMe()),
    );
  }

  registerCompany(payload: RegisterCompanyPayload): Observable<Me> {
    return this.api.post<TokenPair>('/auth/register-company', payload).pipe(
      tap((pair) => this.storeTokens(pair)),
      switchMap(() => this.loadMe()),
    );
  }

  loadMe(): Observable<Me> {
    return this.api.get<Me>('/auth/me').pipe(
      tap((me) => {
        this._me.set(me);
        if (!this._companyId() && me.active_company_id) {
          this._companyId.set(me.active_company_id);
          localStorage.setItem(COMPANY_KEY, me.active_company_id);
        }
      }),
    );
  }

  /** Restores the session from the in-memory token or the httpOnly refresh cookie. */
  ensureSession(): Observable<boolean> {
    if (this._me()) return of(true);
    if (this._token()) {
      return this.loadMe().pipe(
        map(() => true),
        catchError(() => this.refresh().pipe(switchMap(() => this.loadMe()), map(() => true), catchError(() => of(false)))),
      );
    }
    return this.refresh().pipe(
      switchMap(() => this.loadMe()),
      map(() => true),
      catchError(() => of(false)),
    );
  }

  refresh(): Observable<string> {
    if (this.refreshInFlight$) return this.refreshInFlight$;
    this.refreshInFlight$ = this.api.post<TokenPair>('/auth/refresh', {}).pipe(
      tap((pair) => this.storeTokens(pair)),
      map((pair) => pair.access_token),
      finalize(() => (this.refreshInFlight$ = null)),
      shareReplay(1),
    );
    return this.refreshInFlight$;
  }

  switchCompany(companyId: string): Observable<Me> {
    return this.api.post<TokenPair>('/auth/switch-company', { company_id: companyId }).pipe(
      tap((pair) => {
        this.storeTokens(pair);
        this._companyId.set(companyId);
        localStorage.setItem(COMPANY_KEY, companyId);
      }),
      switchMap(() => this.loadMe()),
    );
  }

  logout(): void {
    const token = this._token();
    if (token) {
      this.api.post('/auth/logout', {}).subscribe({ next: () => undefined, error: () => undefined });
    }
    this.clearSession();
    void this.router.navigate(['/login']);
  }

  forceLogout(): void {
    this.clearSession();
    void this.router.navigate(['/login']);
  }

  forgotPassword(email: string): Observable<{ message: string }> {
    return this.api.post<{ message: string }>('/auth/forgot-password', { email });
  }

  resetPassword(token: string, newPassword: string): Observable<{ message: string }> {
    return this.api.post<{ message: string }>('/auth/reset-password', { token, new_password: newPassword });
  }

  activate(token: string, password: string): Observable<{ message: string }> {
    return this.api.post<{ message: string }>('/auth/activate', { token, password });
  }

  changePassword(currentPassword: string, newPassword: string): Observable<{ message: string }> {
    return this.api.post<{ message: string }>('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  updateProfileLocally(fullName: string, phone?: string | null): void {
    const me = this._me();
    if (!me) return;
    this._me.set({ ...me, user: { ...me.user, full_name: fullName, phone: phone ?? me.user.phone } });
  }

  requireToken(): string {
    const token = this._token();
    if (!token) throw new Error('Not authenticated');
    return token;
  }
}
