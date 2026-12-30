export type UserRole = 'customer' | 'collector' | 'recycler' | 'admin';

export type PickupStatus =
  | 'pending'
  | 'needs_review'
  | 'approved'
  | 'assigned'
  | 'assignment_failed'
  | 'on_the_way'
  | 'collected'
  | 'received'
  | 'processed'
  | 'rejected'
  | 'cancelled';

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone?: string | null;
  city?: string | null;
  role: UserRole;
  is_active: boolean;
  is_approved: boolean;
  preferred_language: 'en' | 'ta';
  created_at?: string;
}

export interface ItemSummary {
  id: string;
  qr_id: string;
  category: string;
  item_name: string;
  quantity: number;
  passport_status: PickupStatus;
  actual_weight_kg?: number | null;
  weight_verified: boolean;
  received_quantity?: number | null;
  processing_notes?: string | null;
}

export interface PickupRequestRecord {
  id: string;
  request_code: string;
  customer_id: string;
  category: string;
  item_name: string;
  quantity: number;
  description?: string | null;
  photo_url?: string | null;
  evidence_photo_url?: string | null;
  gps_verified?: boolean;
  collection_distance_meters?: number | null;
  address_line: string;
  city: string;
  postal_code?: string | null;
  latitude: number;
  longitude: number;
  preferred_date: string;
  preferred_time_slot: string;
  priority: 'low' | 'normal' | 'high' | 'bulk';
  status: PickupStatus;
  validation_status: 'pending' | 'valid' | 'needs_review' | 'rejected';
  validation_notes?: string | null;
  assigned_recycler_id?: string | null;
  actual_measured_weight_kg?: number | null;
  weight_verification_status: 'not_recorded' | 'unverified' | 'verified';
  cancellation_reason?: string | null;
  created_at: string;
  updated_at?: string;
  qr_id?: string | null;
  items?: ItemSummary[];
}

export interface PublicPassport {
  qr_id: string;
  request_code?: string | null;
  item_name: string;
  category: string;
  quantity: number;
  current_status: PickupStatus;
  city?: string | null;
  actual_weight_kg?: number | null;
  weight_verified: boolean;
  received_quantity?: number | null;
  received_at?: string | null;
  processed_at?: string | null;
  processing_notes?: string | null;
  recycler?: {
    facility_name: string;
    city: string;
    is_authorized: boolean;
  } | null;
  certificate_status: 'not_uploaded' | 'uploaded' | 'pending_verification' | 'verified' | 'rejected';
  verified_certificate?: {
    certificate_number: string;
    processing_method?: string;
    verified_at?: string;
  } | null;
  timeline: { status: string; timestamp: string; note?: string | null }[];
  privacy_notice?: string;
}

export interface AssignmentRecord {
  id: string;
  pickup_request_id: string;
  collector_id: string;
  status: 'offered' | 'accepted' | 'rejected' | 'timed_out' | 'on_the_way' | 'arrived' | 'completed' | 'cancelled';
  distance_km?: number | null;
  assignment_score?: number | null;
  assignment_reason?: string | null;
  attempt_number: number;
  is_active: boolean;
  offered_at: string;
  started_trip_at?: string | null;
  arrived_at?: string | null;
  completed_at?: string | null;
  navigation_url?: string | null;
  handover?: {
    id?: string | null;
    gps_verified: boolean;
    verified_distance_meters?: number | null;
    verified_accuracy_meters?: number | null;
    evidence_photo_url?: string | null;
    customer_confirmed: boolean;
    collector_confirmed: boolean;
    actual_measured_weight_kg?: number | null;
    completed_at?: string | null;
  } | null;
  pickup?: {
    id: string;
    request_code: string;
    category: string;
    item_name: string;
    quantity: number;
    address_line: string;
    city: string;
    latitude: number;
    longitude: number;
    preferred_date: string;
    preferred_time_slot: string;
    status: PickupStatus;
    qr_id?: string | null;
  } | null;
}

export interface RecyclerRecord {
  id: string;
  pickup_request_id: string;
  request_code: string;
  qr_id: string;
  category: string;
  item_name: string;
  expected_quantity: number;
  received_quantity?: number | null;
  actual_weight_kg?: number | null;
  weight_verified: boolean;
  status: PickupStatus;
  processing_notes?: string | null;
  received_at?: string | null;
  processed_at?: string | null;
  certificates: {
    id: string;
    certificate_number: string;
    file_name: string;
    file_url: string;
    status: 'uploaded' | 'pending_verification' | 'verified' | 'rejected';
    processing_method?: string | null;
    verification_notes?: string | null;
    created_at: string;
  }[];
}

export interface ComplaintRecord {
  id: string;
  pickup_request_id?: string | null;
  reporter_id?: string;
  reporter_role: string;
  category: string;
  subject: string;
  description: string;
  status: 'open' | 'under_review' | 'resolved' | 'rejected';
  resolution_notes?: string | null;
  created_at: string;
}

export interface SafetyAlertRecord {
  id: string;
  user_id: string;
  assignment_id?: string | null;
  alert_type: 'sos' | 'missed_check_in' | 'unsafe_situation' | 'fraud_flag';
  severity: 'low' | 'medium' | 'high' | 'critical';
  message: string;
  latitude?: number | null;
  longitude?: number | null;
  status: 'open' | 'acknowledged' | 'resolved';
  resolution_notes?: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  title: string;
  body: string;
  notification_type: string;
  related_entity_type?: string | null;
  related_entity_id?: string | null;
  delivery_status: string;
  is_read: boolean;
  created_at: string;
}

export interface ImpactDashboardData {
  scope?: 'customer' | 'collector' | 'recycler' | 'platform';
  has_completed_pickups?: boolean;
  total_collected_items: number;
  total_received_items: number;
  verified_processed_items: number;
  verified_actual_weight_kg: number;
  unverified_measured_weight_kg: number;
  verified_certificates: number;
  estimated_co2_avoided_kg: number;
  impact_estimate_note: string;
  by_category: { category: string; count: number }[];
  monthly_collection: { month: string; count: number }[];
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total_records: number;
  total_pages: number;
}

export interface AiSuggestedAction {
  type: 'navigate' | 'confirm_required';
  label: string;
  target: string;
  requires_confirmation?: boolean;
}

export interface AiChatMessageItem {
  role: 'user' | 'assistant';
  content: string;
  provider?: string;
  errorType?: string | null;
  retryText?: string;
  retryViaVoice?: boolean;
  suggested_actions?: AiSuggestedAction[];
  disclaimer?: string | null;
  timestamp: string;
}
