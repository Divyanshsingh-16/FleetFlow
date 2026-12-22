import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, provideRouter, RouterStateSnapshot, UrlTree } from '@angular/router';
import { AuthService } from './auth.service';
import { permissionGuard } from './guards';

describe('permissionGuard', () => {
  const route = { data: { permissions: ['vehicles:read'] } } as unknown as ActivatedRouteSnapshot;
  const state = { url: '/vehicles' } as RouterStateSnapshot;

  function run(canAny: (permissions: string[]) => boolean): boolean | UrlTree {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: AuthService, useValue: { canAny } }],
    });
    return TestBed.runInInjectionContext(() => permissionGuard(route, state)) as boolean | UrlTree;
  }

  it('allows access when the user holds one of the permissions', () => {
    expect(run(() => true)).toBe(true);
  });

  it('redirects to the 403 page when permission is missing', () => {
    const result = run(() => false);
    expect(result instanceof UrlTree).toBe(true);
    expect((result as UrlTree).toString()).toBe('/403');
  });

  it('allows routes that declare no permissions', () => {
    TestBed.configureTestingModule({ providers: [provideRouter([]), { provide: AuthService, useValue: { canAny: () => false } }] });
    const result = TestBed.runInInjectionContext(() => permissionGuard({ data: {} } as ActivatedRouteSnapshot, state));
    expect(result).toBe(true);
  });
});
