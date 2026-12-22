export interface NavItem {
  label: string;
  icon: string;
  route: string;
  permissions?: string[];
}

export interface NavSection {
  label: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    label: 'Overview',
    items: [{ label: 'Dashboard', icon: 'dashboard', route: '/dashboard', permissions: ['analytics:read'] }],
  },
  {
    label: 'Fleet Operations',
    items: [
      { label: 'Vehicles', icon: 'local_shipping', route: '/vehicles', permissions: ['vehicles:read'] },
      { label: 'Drivers', icon: 'badge', route: '/drivers', permissions: ['drivers:read'] },
      { label: 'Vehicle Documents', icon: 'description', route: '/vehicle-documents', permissions: ['vehicles:read'] },
      { label: 'Maintenance', icon: 'build', route: '/maintenance', permissions: ['maintenance:read'] },
      { label: 'Fuel Management', icon: 'local_gas_station', route: '/fuel', permissions: ['fuel:read'] },
    ],
  },
  {
    label: 'Logistics',
    items: [
      { label: 'Shipments', icon: 'inventory_2', route: '/shipments', permissions: ['shipments:read_all'] },
      { label: 'Trips', icon: 'route', route: '/trips', permissions: ['trips:read_all'] },
      { label: 'Dispatch Board', icon: 'assignment', route: '/dispatch', permissions: ['trips:read_all'] },
      { label: 'Live Tracking', icon: 'my_location', route: '/tracking', permissions: ['tracking:read'] },
      { label: 'Customers', icon: 'groups', route: '/customers', permissions: ['customers:read'] },
    ],
  },
  {
    label: 'Finance',
    items: [
      { label: 'Expenses', icon: 'payments', route: '/expenses', permissions: ['expenses:read'] },
      { label: 'Fuel Costs', icon: 'local_gas_station', route: '/costs/fuel', permissions: ['fuel:read'] },
      { label: 'Maintenance Costs', icon: 'build_circle', route: '/costs/maintenance', permissions: ['maintenance:read'] },
    ],
  },
  {
    label: 'Analytics',
    items: [
      { label: 'Fleet Analytics', icon: 'insights', route: '/analytics/fleet', permissions: ['analytics:read'] },
      { label: 'Delivery Reports', icon: 'assessment', route: '/analytics/deliveries', permissions: ['analytics:read'] },
      { label: 'Driver Performance', icon: 'query_stats', route: '/analytics/drivers', permissions: ['analytics:read'] },
      { label: 'Expense Reports', icon: 'receipt_long', route: '/analytics/expenses', permissions: ['analytics:read'] },
    ],
  },
  {
    label: 'Administration',
    items: [
      { label: 'Users', icon: 'manage_accounts', route: '/admin/users', permissions: ['users:read'] },
      { label: 'Roles & Permissions', icon: 'admin_panel_settings', route: '/admin/roles', permissions: ['roles:read'] },
      { label: 'Company Settings', icon: 'settings', route: '/admin/company', permissions: ['company:read'] },
      { label: 'Audit Logs', icon: 'history', route: '/admin/audit-logs', permissions: ['audit:read'] },
    ],
  },
  {
    label: 'Driver Portal',
    items: [{ label: 'My Trips', icon: 'person_pin_circle', route: '/driver/trips', permissions: ['trips:read_own'] }],
  },
  {
    label: 'Customer Portal',
    items: [{ label: 'My Shipments', icon: 'package_2', route: '/customer/shipments', permissions: ['shipments:read_own'] }],
  },
];
