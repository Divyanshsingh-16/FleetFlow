import { Routes } from '@angular/router';
import { authGuard, guestGuard, permissionGuard } from './core/guards';
import { AuthPageComponent } from './features/auth/auth-page';
import { StatePageComponent } from './features/state/state-page';
import { ShellComponent } from './layout/shell';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
  { path: 'login', component: AuthPageComponent, canActivate: [guestGuard], data: { mode: 'login' } },
  { path: 'register', component: AuthPageComponent, canActivate: [guestGuard], data: { mode: 'register' } },
  { path: 'forgot-password', component: AuthPageComponent, canActivate: [guestGuard], data: { mode: 'forgot' } },
  { path: 'reset-password', component: AuthPageComponent, data: { mode: 'reset' } },
  { path: 'activate', component: AuthPageComponent, data: { mode: 'activate' } },
  {
    path: '',
    component: ShellComponent,
    canActivate: [authGuard],
    children: [
      {
        path: 'dashboard',
        loadComponent: () => import('./features/dashboard/dashboard-page').then((m) => m.DashboardPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['analytics:read'] },
      },
      {
        path: '403',
        component: StatePageComponent,
        data: { code: 403, title: 'Access denied', message: 'Your role does not include permission for this area. Ask your company administrator.' },
      },
      {
        path: 'account',
        loadComponent: () => import('./features/account/account-page').then((m) => m.AccountPageComponent),
      },
    ],
  },
  {
    path: '**',
    component: StatePageComponent,
    data: { code: 404, title: 'Page not found', message: 'The page you are looking for does not exist or has moved.' },
  },
];
