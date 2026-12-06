import { ApiError } from "../api/errors";
import type {
  ChecklistItem,
  CheckRun,
  Draft,
  FeatureFlags,
  FixResult,
  Me,
  ModerationItem,
  Profile,
  Project,
  Resource,
  ResourceFlag,
  Revision,
  RevisionWithCheck,
} from "../api/types";
import {
  checkRuns as fixtureChecks,
  checklist as fixtureChecklist,
  demoProject,
  demoUsers,
  featureFlagsOff,
  featureFlagsOn,
  insights,
  moderationQueue as fixtureQueue,
  profile as fixtureProfile,
  programmes,
  resourceFlags as fixtureFlags,
  resources as fixtureResources,
  revisions as fixtureRevisions,
  sampleDrafts,
  subjects,
} from "./fixtures";

const DEMO_ROLE_KEY = "anvay-demo-role";
const DEMO_FEATURE_KEY = "anvay-demo-tier3";

let nextId = 700;
let projects: Project[] = [{ ...demoProject }];
let revisions: Revision[] = fixtureRevisions.map((revision) => ({ ...revision }));
let checks: CheckRun[] = fixtureChecks.map((check) => ({
  ...check,
  summary: { ...check.summary },
  warnings: [...check.warnings],
  results: check.results.map((result) => ({ ...result })),
}));
let checklist: ChecklistItem[] = fixtureChecklist.map((item) => ({ ...item }));
let resources: Resource[] = fixtureResources.map((resource) => ({ ...resource }));
let moderationQueue: ModerationItem[] = fixtureQueue.map((item) => ({
  ...item,
  resource: { ...item.resource },
}));
let flags: ResourceFlag[] = fixtureFlags.map((flag) => ({ ...flag }));
let profiles: Profile[] = [{ ...fixtureProfile }];
const drafts: Array<{ projectId: string; draft: Draft }> = sampleDrafts.map(
  (draft) => ({ projectId: demoProject.id, draft: { ...draft } }),
);
let uploadCount = 0;

function makeId(): string {
  nextId += 1;
  return `00000000-0000-4000-8000-${nextId.toString().padStart(12, "0")}`;
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function bodyRecord(init: RequestInit): Record<string, unknown> {
  if (typeof init.body === "string") {
    const parsed: unknown = JSON.parse(init.body);
    return record(parsed) ? parsed : {};
  }
  if (typeof FormData !== "undefined" && init.body instanceof FormData) {
    return Object.fromEntries(init.body.entries());
  }
  return {};
}

function isStringArray(value: unknown): value is string[] {
  return (
    Array.isArray(value) &&
    value.every((item): item is string => typeof item === "string")
  );
}

function isProfileRules(value: unknown): value is Profile["rules"] {
  if (!record(value)) return false;
  const page = value.page;
  const body = value.body;
  const headings = value.headings;
  const pageNumbers = value.page_numbers;
  const toc = value.toc;
  const captions = value.captions;
  if (
    !record(page) ||
    !record(page.margins_cm) ||
    !record(body) ||
    !record(headings) ||
    !record(headings.levels) ||
    !record(pageNumbers) ||
    !record(toc) ||
    !record(captions)
  ) {
    return false;
  }
  const margins = page.margins_cm;
  const levels = Object.values(headings.levels);
  return (
    typeof page.size === "string" &&
    ["top", "bottom", "left", "right"].every(
      (key) => typeof margins[key] === "number",
    ) &&
    typeof body.font === "string" &&
    typeof body.size_pt === "number" &&
    typeof body.line_spacing === "number" &&
    typeof body.space_after_pt === "number" &&
    typeof headings.numbering === "string" &&
    levels.every(
      (level) =>
        record(level) &&
        typeof level.size_pt === "number" &&
        typeof level.bold === "boolean" &&
        (level.case === "upper" ||
          level.case === "title" ||
          level.case === "sentence"),
    ) &&
    typeof pageNumbers.required === "boolean" &&
    [
      "footer_left",
      "footer_center",
      "footer_right",
      "header_left",
      "header_center",
      "header_right",
    ].includes(String(pageNumbers.position)) &&
    typeof toc.required === "boolean" &&
    typeof toc.as_field === "boolean" &&
    typeof captions.figure === "string" &&
    typeof captions.table === "string"
  );
}

function profileFromBody(
  body: Record<string, unknown>,
  previous?: Profile,
): Profile {
  const requiredSections = body.required_sections;
  if (
    requiredSections !== undefined &&
    !isStringArray(requiredSections)
  ) {
    throw new ApiError(400, "invalid_profile", "Required sections must be a list of names.");
  }
  if (body.rules !== undefined && !isProfileRules(body.rules)) {
    throw new ApiError(400, "invalid_profile", "Profile rule settings are not valid.");
  }
  const id = typeof body.id === "string" ? body.id : previous?.id;
  const name = typeof body.name === "string" ? body.name : previous?.name;
  if (!id || !name) {
    throw new ApiError(400, "invalid_profile", "Profile name and id are required.");
  }
  return {
    id,
    name,
    version: previous ? previous.version + 1 : 1,
    is_active: true,
    rules: isProfileRules(body.rules)
      ? body.rules
      : previous?.rules ?? fixtureProfile.rules,
    required_sections: isStringArray(requiredSections)
      ? requiredSections
      : previous?.required_sections ?? fixtureProfile.required_sections,
  };
}

function currentUser(): Me {
  const role = window.localStorage.getItem(DEMO_ROLE_KEY);
  if (role === "student" || role === "guide" || role === "admin") {
    return { ...demoUsers[role], roles: [...demoUsers[role].roles] };
  }
  return { ...demoUsers.guest, roles: [] };
}

export function setMockRole(role: "guest" | "student" | "guide" | "admin"): void {
  if (role === "guest") window.localStorage.removeItem(DEMO_ROLE_KEY);
  else window.localStorage.setItem(DEMO_ROLE_KEY, role);
}

export function setMockTier3(enabled: boolean): void {
  window.localStorage.setItem(DEMO_FEATURE_KEY, enabled ? "all" : "off");
}

function currentFeatureFlags(): FeatureFlags {
  return window.localStorage.getItem(DEMO_FEATURE_KEY) === "all"
    ? { ...featureFlagsOn }
    : { ...featureFlagsOff };
}

function makeCheckRun(revisionId: string, improved: boolean): CheckRun {
  const source = fixtureChecks[improved ? 1 : 0];
  const results = source.results.map((result) => ({ ...result }));
  const summary = { ...source.summary };
  const id = makeId();
  return {
    ...source,
    id,
    revision_id: revisionId,
    created_at: new Date().toISOString(),
    summary,
    warnings: [...source.warnings],
    results,
  };
}

function findProject(projectId: string): Project {
  const project = projects.find((item) => item.id === projectId);
  if (!project) {
    throw new ApiError(404, "not_found", "Project not found.");
  }
  return project;
}

function findRevision(revisionId: string): Revision {
  const revision = revisions.find((item) => item.id === revisionId);
  if (!revision) {
    throw new ApiError(404, "not_found", "Revision not found.");
  }
  return revision;
}

function makeChecklistItems(
  projectId: string,
  rawText: string,
  source: ChecklistItem["source"],
  category?: ChecklistItem["category"],
): ChecklistItem[] {
  const keywordRules: Array<[RegExp, string]> = [
    [/margin/i, "R01"],
    [/\bfont\b/i, "R02"],
    [/spacing|line space/i, "R03"],
    [/heading style/i, "R04"],
    [/heading numbering|number headings/i, "R05"],
    [/heading format|heading case/i, "R06"],
    [/page number/i, "R07"],
    [/required section/i, "R08"],
    [/table of contents|\btoc\b/i, "R09"],
    [/caption/i, "R10"],
  ];

  return rawText
    .split(/\r?\n/)
    .map((text) => text.trim())
    .filter(Boolean)
    .map((text): ChecklistItem => {
      const linkedRule = keywordRules.find(([pattern]) => pattern.test(text))?.[1] ?? null;
      return {
        id: makeId(),
        project_id: projectId,
        text,
        category: category ?? (linkedRule ? "format" : "content"),
        source,
        status: "open",
        resolved_by: null,
        linked_rule_id: linkedRule,
        created_at: new Date().toISOString(),
      };
    });
}

function applyRuleResolutions(projectId: string, checkRun: CheckRun): void {
  const passingRules = new Set(
    checkRun.results
      .filter((result) => result.status === "pass")
      .map((result) => result.rule_id),
  );
  checklist = checklist.map((item) => {
    if (item.project_id !== projectId || !item.linked_rule_id) return item;
    if (passingRules.has(item.linked_rule_id)) {
      return { ...item, status: "resolved", resolved_by: "rule" };
    }
    if (item.resolved_by === "rule") {
      return { ...item, status: "open", resolved_by: null };
    }
    return item;
  });
}

function matchingResource(path: string): Resource | undefined {
  const id = path.split("/")[3];
  return (
    resources.find((resource) => resource.id === id) ??
    moderationQueue.find((item) => item.resource.id === id)?.resource
  );
}

async function dispatch(path: string, init: RequestInit): Promise<unknown> {
  const method = (init.method ?? "GET").toUpperCase();
  const url = new URL(path, "http://localhost");
  const pathname = url.pathname;
  const body = bodyRecord(init);

  if (pathname === "/api/health" && method === "GET") {
    return { status: "ok", llm_configured: false };
  }
  if (pathname === "/api/features" && method === "GET") {
    return currentFeatureFlags();
  }
  if (pathname === "/api/me" && method === "GET") {
    return currentUser();
  }
  if (pathname === "/api/auth/guest" && method === "POST") {
    setMockRole("guest");
    return currentUser();
  }
  if (pathname === "/api/auth/register" && method === "POST") {
    setMockRole("student");
    return currentUser();
  }
  if (pathname === "/api/auth/login" && method === "POST") {
    const email = String(body.email ?? "").toLowerCase();
    const user = Object.values(demoUsers).find(
      (candidate) => candidate.email?.toLowerCase() === email,
    );
    if (!user || String(body.password ?? "").length < 4) {
      throw new ApiError(401, "invalid_credentials", "Email or password is incorrect.");
    }
    const role = user.roles[0];
    if (role) setMockRole(role);
    else setMockRole("guest");
    return currentUser();
  }
  if (pathname === "/api/auth/logout" && method === "POST") {
    setMockRole("guest");
    return { message: "Signed out." };
  }
  if (pathname === "/api/programmes" && method === "GET") {
    return programmes;
  }
  const subjectMatch = pathname.match(
    /^\/api\/programmes\/([^/]+)\/semesters\/(\d+)\/subjects$/,
  );
  if (subjectMatch && method === "GET") {
    const programmeIndex = programmes.findIndex(
      (programme) => programme.id === subjectMatch[1],
    );
    if (programmeIndex < 0) {
      throw new ApiError(404, "not_found", "Programme not found.");
    }
    if (Number(subjectMatch[2]) !== 5) return [];
    return subjects.slice(programmeIndex * 5, programmeIndex * 5 + 5);
  }
  const subjectUnitsMatch = pathname.match(/^\/api\/subjects\/([^/]+)\/units$/);
  if (subjectUnitsMatch && method === "GET") {
    return [
      { id: makeId(), subject_id: subjectUnitsMatch[1], number: 1, title: "Foundations" },
      { id: makeId(), subject_id: subjectUnitsMatch[1], number: 2, title: "Core methods" },
      { id: makeId(), subject_id: subjectUnitsMatch[1], number: 3, title: "Applications" },
    ];
  }
  if (pathname === "/api/resources" && method === "GET") {
    const query = (url.searchParams.get("q") ?? "").toLowerCase();
    const subjectId = url.searchParams.get("subject_id");
    const type = url.searchParams.get("type");
    const year = url.searchParams.get("year");
    const session = url.searchParams.get("exam_session");
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const limit = Number(url.searchParams.get("limit") ?? 20);
    return resources
      .filter((resource) => resource.status === "published")
      .filter((resource) => !subjectId || resource.subject_id === subjectId)
      .filter((resource) => !type || resource.type === type)
      .filter((resource) => !year || resource.academic_year === Number(year))
      .filter((resource) => !session || resource.exam_session === session)
      .filter(
        (resource) =>
          !query ||
          `${resource.title} ${resource.subject_name.replace(/[()]/g, "")} ${resource.academic_year}`
            .toLowerCase()
            .includes(query),
      )
      .slice(offset, offset + limit);
  }
  const resourceMatch = pathname.match(/^\/api\/resources\/([^/]+)(?:\/(.*))?$/);
  if (resourceMatch && method === "GET" && !resourceMatch[2]) {
    const resource = matchingResource(pathname);
    if (!resource || resource.status !== "published") {
      throw new ApiError(404, "not_found", "Paper not found.");
    }
    return resource;
  }
  if (resourceMatch && resourceMatch[2] === "flags" && method === "POST") {
    const created: ResourceFlag = {
      id: makeId(),
      resource_id: resourceMatch[1],
      reason: String(body.reason ?? ""),
      status: "open",
      created_at: new Date().toISOString(),
    };
    flags = [...flags, created];
    return created;
  }
  const insightsMatch = pathname.match(/^\/api\/subjects\/([^/]+)\/insights$/);
  if (insightsMatch && method === "GET") {
    const result = insights.find((item) => item.subject_id === insightsMatch[1]);
    if (!result) throw new ApiError(404, "not_found", "Insights are not available for this subject.");
    return result;
  }

  if (pathname === "/api/report-profiles" && method === "GET") return profiles;
  const profileMatch = pathname.match(/^\/api\/report-profiles\/([^/]+)$/);
  if (profileMatch && method === "GET") {
    const result = profiles.find((item) => item.id === profileMatch[1]);
    if (!result) throw new ApiError(404, "not_found", "Report profile not found.");
    return result;
  }
  if (pathname === "/api/report-profiles" && method === "POST") {
    const created = profileFromBody(body);
    profiles = [...profiles, created];
    return created;
  }
  if (profileMatch && method === "PUT") {
    const old = profiles.find((item) => item.id === profileMatch[1]);
    if (!old) throw new ApiError(404, "not_found", "Report profile not found.");
    const updated = profileFromBody(body, old);
    profiles = profiles.map((item) =>
      item.id === old.id ? { ...item, is_active: false } : item,
    );
    profiles = [...profiles, updated];
    return updated;
  }

  if (pathname === "/api/projects" && method === "GET") return projects;
  if (pathname === "/api/projects" && method === "POST") {
    const selectedProfile = profiles.find((item) => item.id === String(body.profile_id));
    if (!selectedProfile) {
      throw new ApiError(400, "invalid_profile", "Choose a report profile.");
    }
    const created: Project = {
      id: makeId(),
      title: String(body.title ?? "Untitled project"),
      profile_id: selectedProfile.id,
      profile_version: selectedProfile.version,
      profile_name: selectedProfile.name,
      guide: null,
      latest_revision_number: 0,
      created_at: new Date().toISOString(),
    };
    projects = [created, ...projects];
    return created;
  }
  const projectMatch = pathname.match(/^\/api\/projects\/([^/]+)(?:\/(.*))?$/);
  if (projectMatch) {
    const projectId = projectMatch[1];
    const suffix = projectMatch[2] ?? "";
    if (!suffix && method === "GET") return findProject(projectId);
    if (!suffix && method === "DELETE") {
      projects = projects.filter((item) => item.id !== projectId);
      revisions = revisions.filter((item) => item.project_id !== projectId);
      checklist = checklist.filter((item) => item.project_id !== projectId);
      return { message: "Project deleted." };
    }
    if (suffix === "share" && method === "POST") {
      const guide = demoUsers.guide;
      if (String(body.guide_email ?? "").toLowerCase() !== guide.email?.toLowerCase()) {
        throw new ApiError(404, "guide_not_found", "No guide found with that email.");
      }
      const updated = {
        ...findProject(projectId),
        guide: { id: guide.id, display_name: guide.display_name },
      };
      projects = projects.map((item) => (item.id === projectId ? updated : item));
      return updated;
    }
    if (suffix === "revisions" && method === "GET") {
      return revisions.filter((revision) => revision.project_id === projectId);
    }
    if (suffix === "revisions" && method === "POST") {
      findProject(projectId);
      uploadCount += 1;
      const revisionId = makeId();
      const revisionNumber =
        revisions.filter((revision) => revision.project_id === projectId).length + 1;
      const revision: Revision = {
        id: revisionId,
        project_id: projectId,
        number: revisionNumber,
        source: "upload",
        created_at: new Date().toISOString(),
        sha256: `mock-upload-${uploadCount}`,
        latest_check_run_id: "",
      };
      const checkRun = makeCheckRun(revisionId, uploadCount >= 2);
      revision.latest_check_run_id = checkRun.id;
      revisions = [...revisions, revision];
      checks = [...checks, checkRun];
      projects = projects.map((item) =>
        item.id === projectId
          ? { ...item, latest_revision_number: revisionNumber }
          : item,
      );
      applyRuleResolutions(projectId, checkRun);
      return { revision, check_run: checkRun } satisfies RevisionWithCheck;
    }
    if (suffix === "comments" && method === "POST") {
      const created = makeChecklistItems(
        projectId,
        String(body.raw_text ?? ""),
        "student",
      );
      checklist = [...checklist, ...created];
      return created;
    }
    if (suffix === "guide-comments" && method === "POST") {
      const category =
        body.category === "format" || body.category === "content" || body.category === "other"
          ? body.category
          : "content";
      const created = makeChecklistItems(
        projectId,
        String(body.raw_text ?? ""),
        "guide",
        category,
      );
      checklist = [...checklist, ...created];
      return created;
    }
    if (suffix === "checklist" && method === "GET") {
      return checklist.filter((item) => item.project_id === projectId);
    }
    if (suffix === "readiness" && method === "GET") {
      const latestRevision = revisions
        .filter((revision) => revision.project_id === projectId)
        .sort((left, right) => right.number - left.number)[0];
      const latestCheck = latestRevision
        ? checks.find((check) => check.id === latestRevision.latest_check_run_id)
        : undefined;
      return {
        rule_pass_count:
          latestCheck?.summary.pass ?? 0,
        rule_total: latestCheck?.summary.total ?? 10,
        open_items: checklist.filter(
          (item) => item.project_id === projectId && item.status === "open",
        ).length,
        revision_number: latestRevision?.number ?? 0,
        project_id: projectId,
      };
    }
    if (suffix === "drafts" && method === "GET") {
      return drafts
        .filter((entry) => entry.projectId === projectId)
        .map((entry) => entry.draft);
    }
    if (suffix === "drafts" && method === "POST") {
      const created: Draft = {
        id: makeId(),
        section_key: String(body.section_key ?? "abstract"),
        input_text: String(body.input_text ?? ""),
        output_text:
          "Draft from your notes: [student to supply: verified finding] [student to supply: source]",
        model: "fallback",
        label: "AI draft",
        created_at: new Date().toISOString(),
        calls_remaining_today: 19,
      };
      drafts.push({ projectId, draft: created });
      return created;
    }
  }

  const checklistMatch = pathname.match(/^\/api\/checklist-items\/([^/]+)$/);
  if (checklistMatch && method === "PATCH") {
    const old = checklist.find((item) => item.id === checklistMatch[1]);
    if (!old) throw new ApiError(404, "not_found", "Checklist item not found.");
    const updated: ChecklistItem = {
      ...old,
      ...(typeof body.text === "string" ? { text: body.text } : {}),
      ...(body.category === "format" || body.category === "content" || body.category === "other"
        ? { category: body.category }
        : {}),
      ...(body.status === "open" || body.status === "resolved"
        ? {
            status: body.status,
            resolved_by: body.status === "resolved" ? "manual" : null,
          }
        : {}),
    };
    checklist = checklist.map((item) => (item.id === old.id ? updated : item));
    return updated;
  }

  const revisionMatch = pathname.match(/^\/api\/revisions\/([^/]+)\/(.*)$/);
  if (revisionMatch) {
    const revision = findRevision(revisionMatch[1]);
    const action = revisionMatch[2];
    if (action === "checks" && method === "GET") {
      const checkRun = checks.find(
        (check) => check.id === revision.latest_check_run_id,
      );
      if (!checkRun) throw new ApiError(404, "not_found", "Check results not found.");
      return checkRun;
    }
    if (action === "fix" && method === "POST") {
      const nextRevisionId = makeId();
      const nextNumber =
        revisions.filter((item) => item.project_id === revision.project_id).length + 1;
      const nextRevision: Revision = {
        id: nextRevisionId,
        project_id: revision.project_id,
        number: nextNumber,
        source: "fix",
        created_at: new Date().toISOString(),
        sha256: `mock-fix-${nextNumber}`,
        latest_check_run_id: "",
      };
      const checkRun = makeCheckRun(nextRevisionId, true);
      nextRevision.latest_check_run_id = checkRun.id;
      const originalCheck = checks.find(
        (check) => check.id === revision.latest_check_run_id,
      );
      const applied = (originalCheck?.results ?? [])
        .filter((result) => result.status === "fail" && result.fixable)
        .map((result) => ({
          rule_id: result.rule_id,
          change: `Applied the safe ${result.name.toLowerCase()} adjustment.`,
          before: result.detail,
          after: "Now matches the selected report profile.",
        }));
      const skipped = (originalCheck?.results ?? [])
        .filter((result) => result.status === "fail" && !result.fixable)
        .map((result) => ({
          rule_id: result.rule_id,
          reason: "Needs a manual change.",
        }));
      revisions = [...revisions, nextRevision];
      checks = [...checks, checkRun];
      projects = projects.map((item) =>
        item.id === revision.project_id
          ? { ...item, latest_revision_number: nextNumber }
          : item,
      );
      applyRuleResolutions(revision.project_id, checkRun);
      const result: FixResult = {
        revision: nextRevision,
        check_run: checkRun,
        applied,
        skipped,
        text_unchanged: true,
      };
      return result;
    }
  }

  if (pathname === "/api/resources" && method === "POST") {
    if (String(body.rights_confirmed) !== "true") {
      throw new ApiError(400, "rights_required", "Confirm that you have the right to share this paper.");
    }
    const created: Resource = {
      id: makeId(),
      subject_id: String(body.subject_id ?? ""),
      subject_name: subjects.find((subject) => subject.id === body.subject_id)?.name ?? "Subject",
      type: body.type === "notes" ? "notes" : "pyq",
      title: String(body.title ?? "Untitled contribution"),
      description: String(body.description ?? ""),
      exam_session: String(body.exam_session ?? "May"),
      exam_type: "semester_end",
      academic_year: Number(body.academic_year ?? 2024),
      source_label: "Student contribution",
      provenance: "contributed",
      status: "pending_review",
      size_bytes: 0,
      tags: [],
      published_at: new Date().toISOString(),
    };
    moderationQueue = [
      ...moderationQueue,
      {
        resource: created,
        uploader_display_name: currentUser().display_name,
        duplicate_of: null,
        created_at: new Date().toISOString(),
      },
    ];
    resources = [...resources, created];
    return created;
  }
  if (pathname === "/api/moderation/queue" && method === "GET") {
    return moderationQueue;
  }
  if (pathname === "/api/moderation/flags" && method === "GET") return flags;
  const moderationMatch = pathname.match(
    /^\/api\/resources\/([^/]+)\/(approve|reject|unpublish)$/,
  );
  if (moderationMatch && method === "POST") {
    if (
      moderationMatch[2] !== "approve" &&
      !String(body.reason ?? "").trim()
    ) {
      throw new ApiError(
        400,
        "reason_required",
        "Add a reason before changing this paper's status.",
      );
    }
    const resource = matchingResource(`/api/resources/${moderationMatch[1]}`);
    if (!resource) throw new ApiError(404, "not_found", "Paper not found.");
    const status: Resource["status"] =
      moderationMatch[2] === "approve"
        ? "published"
        : moderationMatch[2] === "reject"
          ? "rejected"
          : "unpublished";
    const updated = { ...resource, status };
    resources = resources.map((item) => (item.id === resource.id ? updated : item));
    moderationQueue = moderationQueue.filter(
      (item) => item.resource.id !== resource.id,
    );
    return updated;
  }
  if (pathname === "/api/events" && method === "POST") {
    return { message: "Event recorded." };
  }

  throw new ApiError(404, "not_found", `No mock response is configured for ${method} ${pathname}.`);
}

export async function mockRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  return (await dispatch(path, init)) as T;
}
