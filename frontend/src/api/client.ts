import { mockRequest } from "../mocks/mockApi";
import { mockPdfDataUrl } from "../mocks/mockPdf";
import { ApiError } from "./errors";
import type {
  ChecklistItem,
  Draft,
  FeatureFlags,
  FixResult,
  Health,
  Insights,
  Me,
  ModerationItem,
  Profile,
  Programme,
  Project,
  Readiness,
  Resource,
  ResourceFlag,
  Revision,
  RevisionWithCheck,
  Subject,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (USE_MOCK) {
    return mockRequest<T>(path, init);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
  });
  const responseText = await response.text();
  let payload: unknown = undefined;

  if (responseText) {
    try {
      payload = JSON.parse(responseText) as unknown;
    } catch {
      throw new ApiError(
        response.status,
        "invalid_response",
        "The server returned a response the app could not read.",
      );
    }
  }

  if (!response.ok) {
    const error = isRecord(payload) && isRecord(payload.error) ? payload.error : {};
    const details = isRecord(error.details) ? error.details : {};
    throw new ApiError(
      response.status,
      typeof error.code === "string" ? error.code : "request_failed",
      typeof error.message === "string"
        ? error.message
        : "The request could not be completed.",
      details,
    );
  }

  return payload as T;
}

function jsonBody(value: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(value),
  };
}

export interface CatalogueUnit {
  id: string;
  subject_id: string;
  number: number;
  title: string;
}

export interface ApiMessage {
  message: string;
}

export interface CreateProjectInput {
  title: string;
  profile_id: string;
}

export interface ShareProjectInput {
  guide_email: string;
}

export interface UpdateChecklistInput {
  text?: string;
  category?: ChecklistItem["category"];
  status?: ChecklistItem["status"];
}

export interface DraftInput {
  section_key: string;
  input_text: string;
}

export interface ResourceUploadInput {
  file: File;
  subject_id: string;
  type: Resource["type"];
  title: string;
  description: string;
  academic_year: number;
  exam_session: string;
  exam_type: Resource["exam_type"];
  rights_confirmed: boolean;
}

export const api = {
  getHealth: () => request<Health>("/api/health"),
  getFeatures: () => request<FeatureFlags>("/api/features"),
  getMe: () => request<Me>("/api/me"),
  createGuest: () => request<Me>("/api/auth/guest", { method: "POST" }),
  register: (input: {
    display_name: string;
    email: string;
    password: string;
  }) => request<Me>("/api/auth/register", jsonBody(input)),
  login: (input: { email: string; password: string }) =>
    request<Me>("/api/auth/login", jsonBody(input)),
  logout: () => request<ApiMessage>("/api/auth/logout", { method: "POST" }),

  listProgrammes: () => request<Programme[]>("/api/programmes"),
  getSemesterSubjects: (programmeId: string, semester: number) =>
    request<Subject[]>(
      `/api/programmes/${programmeId}/semesters/${semester}/subjects`,
    ),
  getSubjectUnits: (subjectId: string) =>
    request<CatalogueUnit[]>(`/api/subjects/${subjectId}/units`),
  searchResources: (filters: {
    subject_id?: string;
    type?: Resource["type"];
    year?: number;
    exam_session?: string;
    q?: string;
    limit?: number;
    offset?: number;
  }) => {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== undefined && value !== "") params.set(key, String(value));
    });
    const query = params.toString();
    return request<Resource[] | { items: Resource[] }>(
      `/api/resources${query ? `?${query}` : ""}`,
    ).then((result) => (Array.isArray(result) ? result : result.items));
  },
  getResource: (resourceId: string) =>
    request<Resource>(`/api/resources/${resourceId}`),
  getResourceFileUrl: (resourceId: string, download = false) =>
    USE_MOCK
      ? mockPdfDataUrl
      : `${API_BASE}/api/resources/${resourceId}/file${download ? "?download=1" : ""}`,
  flagResource: (resourceId: string, reason: string) =>
    request<ResourceFlag>(
      `/api/resources/${resourceId}/flags`,
      jsonBody({ reason }),
    ),
  getInsights: (subjectId: string) =>
    request<Insights>(`/api/subjects/${subjectId}/insights`),

  listProfiles: () => request<Profile[]>("/api/report-profiles"),
  getProfile: (profileId: string) =>
    request<Profile>(`/api/report-profiles/${profileId}`),
  createProfile: (input: Omit<Profile, "version" | "is_active">) =>
    request<Profile>("/api/report-profiles", jsonBody(input)),
  updateProfile: (profileId: string, input: Omit<Profile, "version" | "is_active">) =>
    request<Profile>(`/api/report-profiles/${profileId}`, {
      ...jsonBody(input),
      method: "PUT",
    }),

  createProject: (input: CreateProjectInput) =>
    request<Project>("/api/projects", jsonBody(input)),
  listProjects: () => request<Project[]>("/api/projects"),
  getProject: (projectId: string) =>
    request<Project>(`/api/projects/${projectId}`),
  deleteProject: (projectId: string) =>
    request<ApiMessage>(`/api/projects/${projectId}`, { method: "DELETE" }),
  shareProject: (projectId: string, input: ShareProjectInput) =>
    request<Project>(`/api/projects/${projectId}/share`, jsonBody(input)),
  listRevisions: (projectId: string) =>
    request<Revision[]>(`/api/projects/${projectId}/revisions`),
  uploadRevision: (projectId: string, file: File) => {
    const form = new FormData();
    form.set("file", file);
    return request<RevisionWithCheck>(`/api/projects/${projectId}/revisions`, {
      method: "POST",
      body: form,
    });
  },
  getChecks: (revisionId: string) =>
    request<import("./types").CheckRun>(`/api/revisions/${revisionId}/checks`),
  fixRevision: (revisionId: string) =>
    request<FixResult>(`/api/revisions/${revisionId}/fix`, { method: "POST" }),
  getRevisionFileUrl: (revisionId: string) =>
    `${USE_MOCK ? "" : API_BASE}/api/revisions/${revisionId}/file`,

  addComments: (projectId: string, raw_text: string) =>
    request<ChecklistItem[]>(`/api/projects/${projectId}/comments`, jsonBody({ raw_text })),
  getChecklist: (projectId: string) =>
    request<ChecklistItem[]>(`/api/projects/${projectId}/checklist`),
  updateChecklistItem: (itemId: string, input: UpdateChecklistInput) =>
    request<ChecklistItem>(`/api/checklist-items/${itemId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    }),
  addGuideComment: (
    projectId: string,
    input: { raw_text: string; category?: ChecklistItem["category"] },
  ) =>
    request<ChecklistItem[]>(`/api/projects/${projectId}/guide-comments`, jsonBody(input)),
  getReadiness: (projectId: string) =>
    request<Readiness>(`/api/projects/${projectId}/readiness`),

  createDraft: (projectId: string, input: DraftInput) =>
    request<Draft>(`/api/projects/${projectId}/drafts`, jsonBody(input)),
  listDrafts: (projectId: string) =>
    request<Draft[]>(`/api/projects/${projectId}/drafts`),

  contributeResource: (input: ResourceUploadInput) => {
    const form = new FormData();
    Object.entries(input).forEach(([key, value]) => form.set(key, String(value)));
    form.set("file", input.file);
    form.set("rights_confirmed", String(input.rights_confirmed));
    return request<Resource>("/api/resources", { method: "POST", body: form });
  },
  getModerationQueue: () =>
    request<ModerationItem[]>("/api/moderation/queue"),
  approveResource: (resourceId: string) =>
    request<Resource>(`/api/resources/${resourceId}/approve`, { method: "POST" }),
  rejectResource: (resourceId: string, reason: string) =>
    request<Resource>(
      `/api/resources/${resourceId}/reject`,
      jsonBody({ reason }),
    ),
  unpublishResource: (resourceId: string, reason: string) =>
    request<Resource>(
      `/api/resources/${resourceId}/unpublish`,
      jsonBody({ reason }),
    ),
  getModerationFlags: () =>
    request<ResourceFlag[]>("/api/moderation/flags"),
  recordEvent: (name: string, props: Record<string, unknown> = {}) =>
    request<ApiMessage>("/api/events", jsonBody({ name, props })),
};
