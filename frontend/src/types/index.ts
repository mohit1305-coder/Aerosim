export type UserRole = 'Administrator' | 'Engineer' | 'Researcher' | 'Student' | 'Viewer';

export type ProvenanceType = 'THEORETICAL' | 'NUMERICAL_CFD' | 'EXPERIMENTAL' | 'AI_PREDICTED';

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  role: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  is_verified: boolean;
  last_login_at?: string | null;
  created_at: string;
  organizations: Organization[];
  active_organization_id?: string | null;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: User;
}

export interface SessionRecord {
  id: string;
  created_at: string;
  expires_at: string;
  revoked_at?: string | null;
  user_agent?: string | null;
  ip_address?: string | null;
}

export interface AuditLogEntry {
  id: string;
  organization_id?: string | null;
  user_id?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  ip_address?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  app: string;
  environment: string;
  database_connected: boolean;
  storage_backend: string;
  capabilities: {
    openfoam_native: boolean;
    gmsh_native: boolean;
    paraview_native: boolean;
    docker_cli: boolean;
    cfd_mode: string;
  };
}

export type VehicleCategory =
  | 'Sedan'
  | 'SUV'
  | 'Hatchback'
  | 'Sports car'
  | 'Electric vehicle'
  | 'Pickup truck'
  | 'Commercial vehicle'
  | 'Racing vehicle';

export interface VehicleSpecs {
  id?: string;
  mass_kg: number;
  length_m: number;
  width_m: number;
  height_m: number;
  frontal_area_m2: number;
  reference_cd?: number | null;
  ground_clearance_m: number;
  wheel_diameter_m: number;
  tire_width_m: number;
  underbody_config: string;
}

export interface VehicleGeometry {
  id: string;
  vehicle_id: string;
  file_name: string;
  file_format: string;
  storage_key: string;
  file_size_bytes: number;
  sha256_hash: string;
  bbox_min_json?: number[] | null;
  bbox_max_json?: number[] | null;
  triangle_count?: number | null;
  validation_status: string;
  validation_notes?: string | null;
  created_at: string;
}

export interface VehicleVersion {
  id: string;
  vehicle_id: string;
  geometry_id?: string | null;
  version_number: number;
  version_label: string;
  snapshot_json: Record<string, unknown>;
  notes?: string | null;
  created_at: string;
}

export interface Vehicle {
  id: string;
  organization_id: string;
  manufacturer: string;
  model: string;
  year: number;
  category: VehicleCategory;
  description?: string | null;
  created_at: string;
  updated_at: string;
  specs?: VehicleSpecs | null;
  geometries: VehicleGeometry[];
  versions: VehicleVersion[];
}

