export type Role = "student" | "guide" | "admin";
export type UserStatus = "guest" | "active";
export type ResourceType = "pyq" | "notes";
export type Provenance = "admin_seeded" | "contributed";
export type ResourceStatus =
  | "draft"
  | "pending_review"
  | "published"
  | "rejected"
  | "unpublished";
export type CheckStatus = "pass" | "fail" | "cannot_check";
export type ChecklistCategory = "format" | "content" | "other";
export type ChecklistStatus = "open" | "resolved";

export interface FeatureFlags {
  f4_insights: boolean;
  f5_drafting: boolean;
  f7_contribute: boolean;
}

export interface Health {
  status: string;
  llm_configured?: boolean;
}

export interface Me {
  id: string;
  display_name: string;
  email: string | null;
  status: UserStatus;
  roles: Role[];
}

export interface Programme {
  id: string;
  name: string;
  code: string;
}

export interface Subject {
  id: string;
  code: string;
  name: string;
  kind: "core" | "elective";
  semester_no: number;
}

export interface Resource {
  id: string;
  subject_id: string;
  subject_name: string;
  type: ResourceType;
  title: string;
  description: string;
  exam_session: string;
  exam_type: "semester_end" | "internal" | "supplementary" | "N/A";
  academic_year: number;
  source_label: string;
  provenance: Provenance;
  status: ResourceStatus;
  size_bytes: number;
  tags: string[];
  published_at: string;
}

export interface ProfileRules {
  page: {
    size: string;
    margins_cm: { top: number; bottom: number; left: number; right: number };
  };
  body: {
    font: string;
    size_pt: number;
    line_spacing: number;
    space_after_pt: number;
  };
  headings: {
    numbering: string;
    levels: Record<
      string,
      { size_pt: number; bold: boolean; case: "upper" | "title" | "sentence" }
    >;
  };
  page_numbers: {
    required: boolean;
    position:
      | "footer_left"
      | "footer_center"
      | "footer_right"
      | "header_left"
      | "header_center"
      | "header_right";
  };
  toc: { required: boolean; as_field: boolean };
  captions: { figure: string; table: string };
}

export interface Profile {
  id: string;
  name: string;
  version: number;
  is_active: boolean;
  rules: ProfileRules;
  required_sections: string[];
}

export interface Project {
  id: string;
  title: string;
  profile_id: string;
  profile_version: number;
  profile_name: string;
  guide: { id: string; display_name: string } | null;
  latest_revision_number: number;
  created_at: string;
}

export interface Revision {
  id: string;
  project_id: string;
  number: number;
  source: "upload" | "fix";
  created_at: string;
  sha256: string;
  latest_check_run_id: string;
}

export interface CheckResult {
  rule_id: string;
  name: string;
  status: CheckStatus;
  location_ref: string | null;
  detail: string;
  fixable: boolean;
}

export interface CheckRun {
  id: string;
  revision_id: string;
  profile_version: number;
  created_at: string;
  summary: { pass: number; fail: number; cannot_check: number; total: number };
  warnings: string[];
  results: CheckResult[];
}

export interface RevisionWithCheck {
  revision: Revision;
  check_run: CheckRun;
}

export interface AppliedFix {
  rule_id: string;
  change: string;
  before: string;
  after: string;
}

export interface SkippedFix {
  rule_id: string;
  reason: string;
}

export interface FixResult {
  revision: Revision;
  check_run: CheckRun;
  applied: AppliedFix[];
  skipped: SkippedFix[];
  text_unchanged: boolean;
}

export interface ChecklistItem {
  id: string;
  project_id: string;
  text: string;
  category: ChecklistCategory;
  source: "student" | "guide";
  status: ChecklistStatus;
  resolved_by: "rule" | "manual" | null;
  linked_rule_id: string | null;
  created_at: string;
}

export interface Readiness {
  rule_pass_count: number;
  rule_total: number;
  open_items: number;
  revision_number: number;
  project_id: string;
}

export interface InsightSource {
  resource_id: string;
  resource_title: string;
  page_ref: string;
  question_id: string;
}

export interface InsightCell {
  topic_id: string;
  topic: string;
  year: number;
  count: number;
  marks: number | null;
  sources: InsightSource[];
}

export interface Insights {
  subject_id: string;
  subject_name: string;
  papers_analysed: number;
  years: number[];
  matrix: InsightCell[];
  note: string;
}

export interface Draft {
  id: string;
  section_key: string;
  input_text: string;
  output_text: string;
  model: string;
  label: "AI draft";
  created_at: string;
  calls_remaining_today?: number;
}

export interface ModerationItem {
  resource: Resource;
  uploader_display_name: string;
  duplicate_of: string | null;
  created_at: string;
}

export interface ResourceFlag {
  id: string;
  resource_id: string;
  reason: string;
  status: string;
  created_at: string;
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}
