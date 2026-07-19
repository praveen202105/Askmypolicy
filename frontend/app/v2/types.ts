export type Role = "hr_admin" | "manager" | "employee";

export interface Principal {
  user_id: string;
  company_id: string;
  company_name: string;
  company_slug: string;
  employee_id: string;
  employee_code: string;
  full_name: string;
  email: string;
  role: Role;
  job_title: string;
  must_change_password: boolean;
}

export interface Dashboard {
  role: Role;
  employee_count: number;
  pending_leave_count: number;
  open_ticket_count: number;
  unread_notification_count: number;
  leave_remaining: number;
  pending_reimbursement_count: number;
}

export interface Employee {
  id: string;
  user_id: string;
  employee_code: string;
  full_name: string;
  email: string;
  role: Role;
  department: string;
  job_title: string;
  join_date: string;
  manager_employee_id: string | null;
}

export interface LeaveType {
  id: string;
  name: string;
  default_days: number;
  requires_approval: boolean;
  is_active: boolean;
}

export interface LeaveBalance {
  id: string;
  year: number;
  leave_type_id: string;
  leave_type_name: string;
  allocated_days: number;
  used_days: number;
  remaining_days: number;
}

export interface LeaveRequest {
  id: string;
  employee_id: string;
  employee_name: string;
  leave_type_id: string;
  leave_type_name: string;
  start_date: string;
  end_date: string;
  days: number;
  reason: string;
  status: string;
  decision_note: string;
  created_at: string;
}

export interface Ticket {
  id: string;
  employee_name: string;
  subject: string;
  description: string;
  status: string;
  resolution: string;
  created_at: string;
}

export interface Reimbursement {
  id: string;
  employee_id: string;
  employee_name: string;
  amount: number;
  category: "travel" | "meals" | "medical" | "office" | "training" | "other";
  expense_date: string;
  description: string;
  receipt_reference: string;
  status: string;
  decision_note: string;
  created_at: string;
}

export interface Notification {
  id: string;
  title: string;
  message: string;
  kind: string;
  is_read: boolean;
  created_at: string;
}

export interface Policy {
  id: string;
  filename: string;
  content_hash: string;
  chunk_count: number;
  created_at: string;
}

export interface AuditEvent {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  actor_name: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AssistantClaim {
  text: string;
  citations: string[];
  evidence: { label: string; text: string }[];
}

export interface AssistantAnswer {
  status: string;
  message: string;
  claims: AssistantClaim[];
  thread_id: string;
  workflow: string;
  stage: string;
  controls: AssistantControl[];
  draft: Record<string, string | number>;
  action_result: AssistantActionResult | null;
}

export interface AssistantControlOption {
  value: string;
  label: string;
  description: string;
}

export interface AssistantControl {
  name: string;
  kind: "date" | "number" | "text" | "select" | "confirmation";
  label: string;
  placeholder: string;
  required: boolean;
  options: AssistantControlOption[];
}

export interface AssistantActionResult {
  kind: string;
  id: string;
  status: string;
  label: string;
}

export interface AssistantHistoryMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  response: AssistantAnswer | null;
  created_at: string;
}
