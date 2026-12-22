export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ApiError {
  error: { code: string; message: string; details?: unknown; request_id?: string };
}

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  avatar_path?: string | null;
  is_active: boolean;
  is_superadmin: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface Company {
  id: string;
  name: string;
  slug: string;
  status: string;
  subscription_plan: string;
  timezone: string;
  currency: string;
  contact_email?: string | null;
  contact_phone?: string | null;
  address?: string | null;
  logo_path?: string | null;
  settings: Record<string, unknown>;
  created_at?: string;
}

export interface MembershipSummary {
  membership_id: string;
  company: Company;
  roles: string[];
  status: string;
  is_owner: boolean;
}

export interface Me {
  user: UserSummary;
  memberships: MembershipSummary[];
  active_company_id: string | null;
  roles: string[];
  permissions: string[];
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  company_id: string | null;
}

export interface Vehicle {
  id: string;
  company_id: string;
  registration_number: string;
  name: string;
  vehicle_type: string;
  manufacturer?: string | null;
  model?: string | null;
  manufacturing_year?: number | null;
  fuel_type: string;
  capacity: number | string;
  capacity_unit: string;
  chassis_number?: string | null;
  engine_number?: string | null;
  current_odometer: number | string;
  ownership_type: string;
  registration_date?: string | null;
  insurance_expiry?: string | null;
  fitness_expiry?: string | null;
  permit_expiry?: string | null;
  pollution_expiry?: string | null;
  status: string;
  notes?: string | null;
  archived_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Driver {
  id: string;
  company_id: string;
  user_id?: string | null;
  full_name: string;
  email?: string | null;
  phone: string;
  address?: string | null;
  date_of_birth?: string | null;
  license_number: string;
  license_type: string;
  license_expiry?: string | null;
  joined_on?: string | null;
  emergency_contact?: string | null;
  status: string;
  profile_image_path?: string | null;
  archived_at?: string | null;
  created_at: string;
}

export interface Customer {
  id: string;
  company_id: string;
  code: string;
  name: string;
  contact_name?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  city?: string | null;
  country?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  user_id?: string | null;
  status: string;
  notes?: string | null;
  created_at: string;
}

export interface Shipment {
  id: string;
  company_id: string;
  shipment_number: string;
  customer_id: string;
  customer_name?: string | null;
  pickup_address: string;
  pickup_latitude?: number | null;
  pickup_longitude?: number | null;
  delivery_address: string;
  delivery_latitude?: number | null;
  delivery_longitude?: number | null;
  cargo_description?: string | null;
  cargo_weight: number | string;
  cargo_volume?: number | string | null;
  priority: string;
  expected_pickup_at?: string | null;
  expected_delivery_at?: string | null;
  special_instructions?: string | null;
  status: string;
  delivered_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ShipmentHistory {
  id: string;
  from_status?: string | null;
  to_status: string;
  note?: string | null;
  changed_by?: string | null;
  created_at: string;
}

export interface ShipmentTimeline {
  shipment: Shipment;
  history: ShipmentHistory[];
  trip_id?: string | null;
  trip_number?: string | null;
  delivery_proof_id?: string | null;
}

export interface Trip {
  id: string;
  company_id: string;
  trip_number: string;
  vehicle_id?: string | null;
  driver_id?: string | null;
  start_location: string;
  destination: string;
  start_latitude?: number | null;
  start_longitude?: number | null;
  destination_latitude?: number | null;
  destination_longitude?: number | null;
  planned_distance_km?: number | string | null;
  actual_distance_km?: number | string | null;
  estimated_start?: string | null;
  estimated_arrival?: string | null;
  actual_start?: string | null;
  actual_completion?: string | null;
  status: string;
  notes?: string | null;
  vehicle_registration?: string | null;
  driver_name?: string | null;
  shipment_ids: string[];
  created_at: string;
}

export interface TripStop {
  id: string;
  sequence: number;
  kind: string;
  address: string;
  latitude?: number | null;
  longitude?: number | null;
  shipment_id?: string | null;
  status: string;
  arrived_at?: string | null;
  completed_at?: string | null;
  notes?: string | null;
}

export interface TripDetail extends Trip {
  stops: TripStop[];
  shipments: Shipment[];
  expenses_total: number;
}

export interface MaintenanceRecord {
  id: string;
  company_id: string;
  vehicle_id: string;
  vendor_id?: string | null;
  service_type: string;
  service_date: string;
  odometer?: number | string | null;
  description?: string | null;
  parts_cost: number | string;
  labor_cost: number | string;
  total_cost: number | string;
  status: string;
  next_service_date?: string | null;
  next_service_odometer?: number | string | null;
  created_at: string;
}

export interface MaintenanceVendor {
  id: string;
  name: string;
  contact_name?: string | null;
  phone?: string | null;
  email?: string | null;
  address?: string | null;
  is_active: boolean;
}

export interface FuelRecord {
  id: string;
  vehicle_id: string;
  trip_id?: string | null;
  driver_id?: string | null;
  fuel_type: string;
  quantity: number | string;
  unit_price: number | string;
  total_cost: number | string;
  odometer?: number | string | null;
  station_name?: string | null;
  filled_at: string;
  created_at: string;
}

export interface Expense {
  id: string;
  company_id: string;
  vehicle_id?: string | null;
  trip_id?: string | null;
  category: string;
  amount: number | string;
  currency: string;
  description?: string | null;
  incurred_on: string;
  receipt_path?: string | null;
  status: string;
  submitted_by?: string | null;
  approved_by?: string | null;
  approved_at?: string | null;
  created_at: string;
}

export interface GpsDevice {
  id: string;
  vehicle_id: string;
  serial_number: string;
  provider: string;
  label?: string | null;
  status: string;
  last_seen_at?: string | null;
  installed_at?: string | null;
  created_at: string;
  device_secret?: string;
}

export interface LocationPoint {
  id: string;
  vehicle_id: string;
  device_id?: string | null;
  driver_id?: string | null;
  trip_id?: string | null;
  latitude: number;
  longitude: number;
  speed_kmh?: number | null;
  heading?: number | null;
  accuracy_m?: number | null;
  ignition?: boolean | null;
  source: string;
  recorded_at: string;
  received_at: string;
}

export interface LiveVehicle {
  vehicle_id: string;
  registration_number: string;
  name: string;
  status: string;
  latitude?: number | null;
  longitude?: number | null;
  speed_kmh?: number | null;
  heading?: number | null;
  last_seen_at?: string | null;
  online: boolean;
  source?: string | null;
  driver_name?: string | null;
  trip_id?: string | null;
}

export interface Geofence {
  id: string;
  name: string;
  shape: string;
  center_latitude?: number | null;
  center_longitude?: number | null;
  radius_m?: number | null;
  polygon?: unknown;
  alert_on_enter: boolean;
  alert_on_exit: boolean;
  is_active: boolean;
  description?: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  company_id: string;
  user_id: string;
  type: string;
  title: string;
  body?: string | null;
  data: Record<string, unknown>;
  read_at?: string | null;
  created_at: string;
}

export interface DeliveryProof {
  id: string;
  shipment_id: string;
  trip_id?: string | null;
  receiver_name: string;
  receiver_phone?: string | null;
  delivered_at: string;
  photo_path?: string | null;
  signature_path?: string | null;
  notes?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  created_at: string;
}

export interface Dashboard {
  kpis: {
    total_vehicles: number;
    active_vehicles: number;
    available_vehicles: number;
    vehicles_under_maintenance: number;
    total_drivers: number;
    active_trips: number;
    pending_deliveries: number;
    completed_deliveries: number;
    monthly_expenses: number;
    fleet_utilization: number;
  };
  shipment_trend: { month: string; created: number; delivered: number }[];
  delivery_success_rate: number;
  fleet_utilization_by_status: { status: string; count: number }[];
  fuel_consumption: { month: string; liters: number; cost: number }[];
  monthly_expenses: { month: string; amount: number }[];
  driver_performance: DriverPerformance[];
  recent_shipments: Record<string, unknown>[];
  active_trips: Record<string, unknown>[];
  upcoming_maintenance: Record<string, unknown>[];
  expiring_documents: Record<string, unknown>[];
  recent_notifications: NotificationItem[];
  fleet_map: { vehicle_id: string; registration_number?: string; latitude: number; longitude: number; speed_kmh?: number; recorded_at: string; source: string }[];
}

export interface DriverPerformance {
  driver_id: string;
  full_name: string;
  trips_completed: number;
  deliveries_completed: number;
  deliveries_failed: number;
  distance_covered_km: number;
  on_time_rate: number;
  success_rate: number;
}

export interface ReportTable {
  report: string;
  date_from?: string | null;
  date_to?: string | null;
  summary: Record<string, unknown>;
  rows: Record<string, unknown>[];
}

export interface Role {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  is_system: boolean;
  company_id?: string | null;
  permissions: string[];
}

export interface Permission {
  id: string;
  code: string;
  description?: string | null;
}

export interface Membership {
  id: string;
  user_id: string;
  status: string;
  is_owner: boolean;
  job_title?: string | null;
  created_at: string;
  user: UserSummary;
  roles: { id: string; code: string; name: string }[];
}

export interface AuditLog {
  id: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  actor_user_id?: string | null;
  description?: string | null;
  request_id?: string | null;
  created_at: string;
}

export interface VehicleDocument {
  id: string;
  vehicle_id: string;
  document_type: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  expires_at?: string | null;
  uploaded_by?: string | null;
  created_at: string;
}

export interface DriverDocument {
  id: string;
  driver_id: string;
  document_type: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  expires_at?: string | null;
  uploaded_by?: string | null;
  created_at: string;
}
