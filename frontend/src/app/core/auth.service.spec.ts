import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { ApiService } from './api.service';
import { AuthService } from './auth.service';
import { Me, TokenPair } from './models';

const company = {
  id: '11111111-1111-4111-8111-111111111111',
  name: 'Acme',
  slug: 'acme',
  status: 'active',
  subscription_plan: 'trial',
  currency: 'USD',
  timezone: 'UTC',
  settings: {},
};

const tokenPair: TokenPair = {
  access_token: 'access-token',
  refresh_token: 'refresh-token',
  token_type: 'bearer',
  expires_in: 900,
  company_id: company.id,
};

const me: Me = {
  user: {
    id: '22222222-2222-4222-8222-222222222222',
    email: 'admin@acme.test',
    full_name: 'Acme Admin',
    is_active: true,
    is_superadmin: false,
    created_at: new Date().toISOString(),
  },
  memberships: [{ membership_id: '33333333-3333-4333-8333-333333333333', company, roles: ['company_admin'], status: 'active', is_owner: true }],
  active_company_id: company.id,
  roles: ['company_admin'],
  permissions: ['vehicles:read', 'trips:dispatch'],
};

describe('AuthService', () => {
  let service: AuthService;
  let httpMock: HttpTestingController;
  let api: ApiService;

  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate: () => Promise.resolve(true), navigateByUrl: () => Promise.resolve(true) } },
      ],
    });
    service = TestBed.inject(AuthService);
    httpMock = TestBed.inject(HttpTestingController);
    api = TestBed.inject(ApiService);
  });

  afterEach(() => httpMock.verify());

  it('logs in, stores the access token and loads the profile', () => {
    let result: Me | undefined;
    service.login('admin@acme.test', 'Password123').subscribe((value) => (result = value));

    const login = httpMock.expectOne(`${api.baseUrl}/auth/login`);
    expect(login.request.method).toBe('POST');
    expect(login.request.withCredentials).toBe(true);
    login.flush(tokenPair);

    httpMock.expectOne(`${api.baseUrl}/auth/me`).flush(me);

    expect(result?.user.email).toBe('admin@acme.test');
    expect(service.token()).toBe('access-token');
    expect(sessionStorage.getItem('ff_access_token')).toBe('access-token');
    expect(service.activeCompanyId()).toBe(company.id);
  });

  it('checks permissions and superadmin access', () => {
    service['_me'].set(me);
    expect(service.can('vehicles:read')).toBe(true);
    expect(service.can('users:manage')).toBe(false);
    expect(service.canAny(['users:manage', 'trips:dispatch'])).toBe(true);
    service['_me'].set({ ...me, user: { ...me.user, is_superadmin: true }, permissions: [] });
    expect(service.can('users:manage')).toBe(true);
  });

  it('clears the session on logout', () => {
    service['_token'].set('access-token');
    service['_me'].set(me);
    service.logout();
    httpMock.match(`${api.baseUrl}/auth/logout`);
    expect(service.token()).toBeNull();
    expect(service.me()).toBeNull();
    expect(sessionStorage.getItem('ff_access_token')).toBeNull();
  });

  it('rotates the refresh token through the httpOnly cookie', () => {
    let token: string | undefined;
    service.refresh().subscribe((value) => (token = value));
    const request = httpMock.expectOne(`${api.baseUrl}/auth/refresh`);
    expect(request.request.withCredentials).toBe(true);
    request.flush(tokenPair);
    expect(token).toBe('access-token');
  });
});
