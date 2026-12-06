import type {
  CheckRun,
  ChecklistItem,
  Draft,
  FeatureFlags,
  Insights,
  Me,
  ModerationItem,
  Profile,
  Programme,
  Project,
  Resource,
  ResourceFlag,
  Revision,
  Subject,
} from "../api/types";

const uuid = (number: number): string =>
  `00000000-0000-4000-8000-${number.toString().padStart(12, "0")}`;

export const institution = {
  id: uuid(1),
  name: "Anvay Demo Institute",
  code: "ADI",
};

export const programmes: Programme[] = [
  { id: uuid(2), name: "Computer Science and Engineering", code: "CSE" },
  { id: uuid(3), name: "Information Technology", code: "IT" },
];

const courseNames = [
  ["Database Management Systems (DBMS)", "Operating Systems", "Computer Networks", "Theory of Computation", "Software Engineering"],
  ["Database Management Systems (DBMS)", "Web Technologies", "Computer Networks", "Software Engineering", "Data Analytics"],
];

export const subjects: Subject[] = programmes.flatMap((programme, programmeIndex) =>
  courseNames[programmeIndex].map((name, subjectIndex) => ({
    id: uuid(10 + programmeIndex * 10 + subjectIndex),
    code: `${programme.code}5${String(subjectIndex + 1).padStart(2, "0")}`,
    name,
    kind: subjectIndex === 4 ? "elective" : "core",
    semester_no: 5,
  })),
);

const examTypes = ["semester_end", "internal", "supplementary"] as const;
const examSessions = ["May", "November", "December", "April"];

export const resources: Resource[] = subjects.flatMap((subject, subjectIndex) =>
  Array.from({ length: 3 }, (_, itemIndex) => {
    const number = subjectIndex * 3 + itemIndex;
    const type = (number % 3 === 1 ? "notes" : "pyq") as Resource["type"];
    const year = 2021 + (number % 4);
    const contributed = [4, 17, 26].includes(number);
    const demo = [0, 7, 18, 28].includes(number);

    return {
      id: uuid(100 + number),
      subject_id: subject.id,
      subject_name: subject.name,
      type,
      title:
        type === "pyq"
          ? `${subject.code} ${year} question paper`
          : `${subject.name} revision notes`,
      description:
        type === "pyq"
          ? "Sample previous-year paper for the semester."
          : "Student study notes prepared for exam revision.",
      exam_session: examSessions[number % examSessions.length],
      exam_type: examTypes[number % examTypes.length],
      academic_year: year,
      source_label: contributed ? "Student contribution" : "Department sample",
      provenance: contributed ? "contributed" : "admin_seeded",
      status: "published",
      size_bytes: 420_000 + number * 13_700,
      tags: demo ? ["demo-data"] : [],
      published_at: `2024-06-${String((number % 27) + 1).padStart(2, "0")}T09:00:00Z`,
    };
  }),
);

export const featureFlagsOff: FeatureFlags = {
  f4_insights: false,
  f5_drafting: false,
  f7_contribute: false,
};

export const featureFlagsOn: FeatureFlags = {
  f4_insights: true,
  f5_drafting: true,
  f7_contribute: true,
};

export const demoUsers = {
  guest: {
    id: uuid(200),
    display_name: "Guest student",
    email: null,
    status: "guest",
    roles: [],
  },
  student: {
    id: uuid(201),
    display_name: "Meera Shah",
    email: "meera@anvay.example",
    status: "active",
    roles: ["student"],
  },
  guide: {
    id: uuid(202),
    display_name: "Dr. Rao",
    email: "rao@anvay.example",
    status: "active",
    roles: ["guide"],
  },
  admin: {
    id: uuid(203),
    display_name: "Mr. Kiran",
    email: "kiran@anvay.example",
    status: "active",
    roles: ["admin"],
  },
} satisfies Record<string, Me>;

export const profile: Profile = {
  id: "final-year-project",
  name: "Final-year project report (placeholder values)",
  version: 1,
  is_active: true,
  rules: {
    page: {
      size: "A4",
      margins_cm: { top: 2.5, bottom: 2.5, left: 3.5, right: 2.5 },
    },
    body: {
      font: "Times New Roman",
      size_pt: 12,
      line_spacing: 1.5,
      space_after_pt: 6,
    },
    headings: {
      numbering: "decimal",
      levels: {
        "1": { size_pt: 16, bold: true, case: "upper" },
        "2": { size_pt: 14, bold: true, case: "title" },
        "3": { size_pt: 12, bold: true, case: "title" },
      },
    },
    page_numbers: { required: true, position: "footer_center" },
    toc: { required: true, as_field: true },
    captions: {
      figure: "Figure {chapter}.{n}: {text}",
      table: "Table {chapter}.{n}: {text}",
    },
  },
  required_sections: [
    "Certificate",
    "Declaration",
    "Acknowledgement",
    "Abstract",
    "Table of Contents",
    "List of Figures",
    "List of Tables",
    "Introduction",
    "References",
  ],
};

export const demoProject: Project = {
  id: uuid(300),
  title: "Campus navigation project",
  profile_id: profile.id,
  profile_version: 1,
  profile_name: profile.name,
  guide: { id: demoUsers.guide.id, display_name: demoUsers.guide.display_name },
  latest_revision_number: 2,
  created_at: "2024-11-18T06:30:00Z",
};

const ruleNames = [
  "Margins",
  "Body font",
  "Spacing",
  "Heading styles",
  "Heading numbering",
  "Heading format",
  "Page numbers",
  "Required sections",
  "Table of contents",
  "Captions",
];

const ruleDetails = [
  "Left margin is 2.5 cm; expected 3.5 cm.",
  "Body text uses Calibri 11 pt; expected Times New Roman 12 pt.",
  "Line spacing is 1.5, as expected.",
  "Seven chapter titles use manual bold instead of heading styles.",
  "Could not reliably read the numbering style in one heading.",
  "Chapter headings use mixed case; expected uppercase for level 1.",
  "Page numbers are missing from the footer.",
  "All required sections were found.",
  "The table of contents is plain text; expected an updatable field.",
  "Figure captions follow the expected pattern.",
];

const firstStatuses = [
  "fail",
  "fail",
  "pass",
  "fail",
  "cannot_check",
  "fail",
  "fail",
  "pass",
  "fail",
  "pass",
] as const;

const fixedStatuses = [
  "pass",
  "pass",
  "pass",
  "fail",
  "cannot_check",
  "pass",
  "pass",
  "pass",
  "pass",
  "pass",
] as const;

const safeRules = new Set(["R01", "R02", "R03", "R06", "R07", "R09"]);

function makeCheckRun(
  id: string,
  revisionId: string,
  statuses: readonly CheckRun["results"][number]["status"][],
): CheckRun {
  const results = ruleNames.map((name, index) => {
    const ruleId = `R${String(index + 1).padStart(2, "0")}`;
    const status = statuses[index];
    return {
      rule_id: ruleId,
      name,
      status,
      location_ref:
        status === "pass" ? null : `Chapter ${Math.min(index + 1, 3)}; page ${index + 2}`,
      detail:
        status === "cannot_check"
          ? "The style chain could not be read reliably, so this rule needs a manual review."
          : ruleDetails[index],
      fixable: status === "fail" && safeRules.has(ruleId),
    };
  });
  const pass = results.filter((result) => result.status === "pass").length;
  const fail = results.filter((result) => result.status === "fail").length;
  const cannot_check = results.filter(
    (result) => result.status === "cannot_check",
  ).length;

  return {
    id,
    revision_id: revisionId,
    profile_version: profile.version,
    created_at: "2024-11-20T08:15:00Z",
    summary: { pass, fail, cannot_check, total: results.length },
    warnings: ["Profile values are placeholders for the demo."],
    results,
  };
}

export const revisions: Revision[] = [
  {
    id: uuid(301),
    project_id: demoProject.id,
    number: 1,
    source: "upload",
    created_at: "2024-11-19T07:00:00Z",
    sha256: "demo-revision-one",
    latest_check_run_id: uuid(311),
  },
  {
    id: uuid(302),
    project_id: demoProject.id,
    number: 2,
    source: "upload",
    created_at: "2024-11-20T08:00:00Z",
    sha256: "demo-revision-two",
    latest_check_run_id: uuid(312),
  },
];

export const checkRuns: CheckRun[] = [
  makeCheckRun(uuid(311), revisions[0].id, firstStatuses),
  makeCheckRun(uuid(312), revisions[1].id, fixedStatuses),
];

export const checklist: ChecklistItem[] = [
  {
    id: uuid(321),
    project_id: demoProject.id,
    text: "Set the left margin to 3.5 cm.",
    category: "format",
    source: "guide",
    status: "resolved",
    resolved_by: "rule",
    linked_rule_id: "R01",
    created_at: "2024-11-19T09:00:00Z",
  },
  {
    id: uuid(322),
    project_id: demoProject.id,
    text: "Explain how the evaluation sample was selected.",
    category: "content",
    source: "guide",
    status: "open",
    resolved_by: null,
    linked_rule_id: null,
    created_at: "2024-11-19T09:02:00Z",
  },
  {
    id: uuid(323),
    project_id: demoProject.id,
    text: "Use heading styles for chapter titles.",
    category: "format",
    source: "student",
    status: "open",
    resolved_by: null,
    linked_rule_id: "R04",
    created_at: "2024-11-19T09:04:00Z",
  },
];

export const moderationQueue: ModerationItem[] = resources
  .slice(0, 3)
  .map((resource, index) => ({
    resource: {
      ...resource,
      id: uuid(400 + index),
      provenance: "contributed",
      status: "pending_review",
      source_label: "Student contribution",
    },
    uploader_display_name: ["Aarav Patel", "Sana Khan", "Ishita Rao"][index],
    duplicate_of: null,
    created_at: "2024-11-22T10:00:00Z",
  }));

export const resourceFlags: ResourceFlag[] = [
  {
    id: uuid(410),
    resource_id: moderationQueue[0].resource.id,
    reason: "The paper title does not match the file.",
    status: "open",
    created_at: "2024-11-23T09:10:00Z",
  },
  {
    id: uuid(411),
    resource_id: moderationQueue[1].resource.id,
    reason: "This appears to be a duplicate upload.",
    status: "open",
    created_at: "2024-11-23T11:45:00Z",
  },
];

export const insights: Insights[] = subjects.slice(0, 2).map((subject, index) => ({
  subject_id: subject.id,
  subject_name: subject.name,
  papers_analysed: 4,
  note: "Based on 4 papers; not a prediction of future exams.",
  years: [2021, 2022, 2023, 2024],
  matrix: [2021, 2022, 2023, 2024].map((year, yearIndex) => ({
    topic_id: uuid(500 + index),
    topic: index === 0 ? "Relational algebra" : "Process scheduling",
    year,
    count: yearIndex % 2,
    marks: yearIndex % 2 === 0 ? null : 8,
    sources: [
      {
        resource_id: resources[index * 3 + yearIndex].id,
        resource_title: resources[index * 3 + yearIndex].title,
        page_ref: `page ${yearIndex + 2}`,
        question_id: uuid(520 + index * 4 + yearIndex),
      },
    ],
  })),
}));

export const sampleDrafts: Draft[] = [
  {
    id: uuid(600),
    section_key: "abstract",
    input_text: "Prototype notes from the student.",
    output_text:
      "This project explores a campus navigation prototype. [student to supply: evaluation method] [student to supply: measured results]",
    model: "fallback",
    label: "AI draft",
    created_at: "2024-11-25T10:00:00Z",
    calls_remaining_today: 19,
  },
];
