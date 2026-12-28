export const EWASTE_CATEGORIES = [
  'Laptop',
  'Smartphone',
  'Tablet',
  'Monitor',
  'Television',
  'Printer',
  'Battery',
  'Cables & Accessories',
  'Small Appliance',
  'Networking Gear',
] as const;

export const TIME_SLOTS = [
  '09:00 - 11:00',
  '11:00 - 13:00',
  '14:00 - 16:00',
  '16:00 - 18:00',
] as const;

export const SUPPORTED_CITIES = [
  'Chennai',
  'Bengaluru',
  'Coimbatore',
  'Madurai',
  'Hyderabad',
  'Mumbai',
  'Delhi',
] as const;

export const CUSTOMER_COMPLAINT_CATEGORIES = [
  'Collector did not arrive',
  'Wrong item collected',
  'Incorrect behavior',
  'Pickup not completed',
  'Other issue',
] as const;

export const COLLECTOR_COMPLAINT_CATEGORIES = [
  'Customer unavailable',
  'Incorrect address',
  'Customer refused handover',
  'Unsafe pickup situation',
  'Other issue',
] as const;

export const STATUS_LABELS: Record<string, string> = {
  pending: 'Booked',
  needs_review: 'Needs Review',
  approved: 'Approved',
  assigned: 'Collector Assigned',
  assignment_failed: 'Assignment Failed',
  on_the_way: 'On the Way',
  collected: 'Collected',
  received: 'Received by Recycler',
  processed: 'Processed & Verified',
  rejected: 'Rejected',
  cancelled: 'Cancelled',
  offered: 'Offered',
  accepted: 'Accepted',
  arrived: 'Arrived',
  completed: 'Completed',
  open: 'Open',
  under_review: 'Under Review',
  resolved: 'Resolved',
  uploaded: 'Uploaded',
  pending_verification: 'Pending Verification',
  verified: 'Verified',
};

export const JOURNEY_STEPS = [
  { key: 'pending', label: 'Booked' },
  { key: 'approved', label: 'Approved' },
  { key: 'assigned', label: 'Collector Assigned' },
  { key: 'on_the_way', label: 'On the Way' },
  { key: 'collected', label: 'Collected' },
  { key: 'received', label: 'Received by Recycler' },
  { key: 'processed', label: 'Processed & Verified' },
];
