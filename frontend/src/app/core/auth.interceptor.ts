import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { AuthService } from './auth.service';

/** Adds the access token and the active company header to every API call. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthService);
  const token = auth.token();
  const companyId = auth.activeCompanyId();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (companyId) headers['X-Company-Id'] = companyId;
  return next(req.clone({ setHeaders: headers })).pipe(
    catchError((error: HttpErrorResponse) => {
      const isAuthCall = /\/(auth\/login|auth\/refresh|auth\/register-company)/.test(req.url);
      if (error.status === 401 && !isAuthCall && token) {
        // Access token expired: rotate once through the refresh cookie and retry.
        return auth.refresh().pipe(
          switchMap((newToken) => {
            const retryHeaders: Record<string, string> = { Authorization: `Bearer ${newToken}` };
            if (companyId) retryHeaders['X-Company-Id'] = companyId;
            return next(req.clone({ setHeaders: retryHeaders }));
          }),
          catchError(() => {
            auth.forceLogout();
            return throwError(() => error);
          }),
        );
      }
      return throwError(() => error);
    }),
  );
};
