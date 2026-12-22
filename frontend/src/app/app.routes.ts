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
        path: 'vehicles',
        loadComponent: () => import('./features/vehicles/vehicles-page').then((m) => m.VehiclesPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['vehicles:read'] },
      },
      {
        path: 'vehicles/:id',
        loadComponent: () => import('./features/vehicles/vehicle-detail-page').then((m) => m.VehicleDetailPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['vehicles:read'] },
      },
      {
        path: 'drivers',
        loadComponent: () => import('./features/drivers/drivers-page').then((m) => m.DriversPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['drivers:read'] },
      },
      {
        path: 'drivers/:id',
        loadComponent: () => import('./features/drivers/driver-detail-page').then((m) => m.DriverDetailPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['drivers:read'] },
      },
      {
        path: 'maintenance',
        loadComponent: () => import('./features/maintenance/maintenance-page').then((m) => m.MaintenancePageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['maintenance:read'] },
      },
      {
        path: 'fuel',
        loadComponent: () => import('./features/fuel/fuel-page').then((m) => m.FuelPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['fuel:read'] },
      },
      {
        path: 'expenses',
        loadComponent: () => import('./features/expenses/expenses-page').then((m) => m.ExpensesPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['expenses:read'] },
      },
      {
        path: 'customers',
        loadComponent: () => import('./features/customers/customers-page').then((m) => m.CustomersPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['customers:read'] },
      },
      {
        path: 'vehicle-documents',
        loadComponent: () => import('./features/documents/documents-page').then((m) => m.DocumentsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['vehicles:read'] },
      },
      {
        path: 'costs/fuel',
        loadComponent: () => import('./features/analytics/cost-analytics-page').then((m) => m.CostAnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['fuel:read'], mode: 'fuel' },
      },
      {
        path: 'costs/maintenance',
        loadComponent: () => import('./features/analytics/cost-analytics-page').then((m) => m.CostAnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['maintenance:read'], mode: 'maintenance' },
      },
      {
        path: 'shipments',
        loadComponent: () => import('./features/shipments/shipments-page').then((m) => m.ShipmentsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['shipments:read_all'] },
      },
      {
        path: 'shipments/:id',
        loadComponent: () => import('./features/shipments/shipment-detail-page').then((m) => m.ShipmentDetailPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['shipments:read_all', 'shipments:read_own'] },
      },
      {
        path: 'trips',
        loadComponent: () => import('./features/trips/trips-page').then((m) => m.TripsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['trips:read_all'] },
      },
      {
        path: 'trips/:id',
        loadComponent: () => import('./features/trips/trip-detail-page').then((m) => m.TripDetailPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['trips:read_all', 'trips:read_own'] },
      },
      {
        path: 'dispatch',
        loadComponent: () => import('./features/dispatch/dispatch-board-page').then((m) => m.DispatchBoardPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['trips:read_all'] },
      },
      {
        path: 'tracking',
        loadComponent: () => import('./features/tracking/tracking-page').then((m) => m.TrackingPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['tracking:read'] },
      },
      {
        path: 'analytics/fleet',
        loadComponent: () => import('./features/analytics/analytics-page').then((m) => m.AnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['analytics:read'], mode: 'fleet' },
      },
      {
        path: 'analytics/deliveries',
        loadComponent: () => import('./features/analytics/analytics-page').then((m) => m.AnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['analytics:read'], mode: 'deliveries' },
      },
      {
        path: 'analytics/drivers',
        loadComponent: () => import('./features/analytics/analytics-page').then((m) => m.AnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['analytics:read'], mode: 'drivers' },
      },
      {
        path: 'analytics/expenses',
        loadComponent: () => import('./features/analytics/analytics-page').then((m) => m.AnalyticsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['analytics:read'], mode: 'expenses' },
      },
      {
        path: 'admin/users',
        loadComponent: () => import('./features/admin/users-page').then((m) => m.UsersPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['users:read'] },
      },
      {
        path: 'admin/roles',
        loadComponent: () => import('./features/admin/roles-page').then((m) => m.RolesPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['roles:read'] },
      },
      {
        path: 'admin/company',
        loadComponent: () => import('./features/admin/company-settings-page').then((m) => m.CompanySettingsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['company:read'] },
      },
      {
        path: 'admin/audit-logs',
        loadComponent: () => import('./features/admin/audit-logs-page').then((m) => m.AuditLogsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['audit:read'] },
      },
      {
        path: 'driver/trips',
        loadComponent: () => import('./features/driver/driver-trips-page').then((m) => m.DriverTripsPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['trips:read_own'] },
      },
      {
        path: 'customer/shipments',
        loadComponent: () => import('./features/customer/customer-portal-page').then((m) => m.CustomerPortalPageComponent),
        canActivate: [permissionGuard],
        data: { permissions: ['shipments:read_own'] },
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
