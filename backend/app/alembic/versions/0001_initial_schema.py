"""Create the shared ANVAY data model."""

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

UUID = sa.Uuid(as_uuid=True)
TIMESTAMP = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "institutions",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=False, unique=True),
    )
    op.create_table(
        "programmes",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("institution_id", UUID, sa.ForeignKey("institutions.id"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.UniqueConstraint("institution_id", "code"),
    )
    op.create_table(
        "schemes",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("institution_id", UUID, sa.ForeignKey("institutions.id"), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.UniqueConstraint("institution_id", "name", "year"),
    )
    op.create_table(
        "subjects",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("scheme_id", UUID, sa.ForeignKey("schemes.id"), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.UniqueConstraint("scheme_id", "code"),
    )
    op.create_table(
        "subject_offerings",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("programme_id", UUID, sa.ForeignKey("programmes.id"), nullable=False),
        sa.Column("semester_no", sa.Integer(), nullable=False),
        sa.Column("subject_id", UUID, sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.UniqueConstraint("programme_id", "semester_no", "subject_id"),
    )
    op.create_table(
        "units",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("subject_id", UUID, sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.UniqueConstraint("subject_id", "number"),
    )
    op.create_table(
        "topics",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("subject_id", UUID, sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("unit_id", UUID, sa.ForeignKey("units.id"), nullable=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("source_version", sa.String(), nullable=False),
        sa.UniqueConstraint("subject_id", "source_version", "title"),
    )
    op.create_table(
        "users",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True, unique=True),
        sa.Column("password_hash", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "user_roles",
        sa.Column(
            "user_id",
            UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("role", sa.String(), primary_key=True, nullable=False),
    )
    op.create_table(
        "report_profiles",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("institution_id", UUID, sa.ForeignKey("institutions.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("rules_json", sa.JSON(), nullable=False),
        sa.Column("sections_json", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_table(
        "resources",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("subject_id", UUID, sa.ForeignKey("subjects.id"), nullable=False),
        sa.Column("unit_id", UUID, sa.ForeignKey("units.id"), nullable=True),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("exam_session", sa.String(), nullable=False),
        sa.Column("exam_type", sa.String(), nullable=False),
        sa.Column("academic_year", sa.Integer(), nullable=False),
        sa.Column("source_label", sa.String(), nullable=False),
        sa.Column("provenance", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("storage_key", sa.String(), nullable=False),
        sa.Column("mime_type", sa.String(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploader_id", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("published_at", TIMESTAMP, nullable=True),
        sa.Column("duplicate_of", UUID, sa.ForeignKey("resources.id"), nullable=True),
    )
    op.create_index(
        "ix_resources_subject_type_year",
        "resources",
        ["subject_id", "type", "academic_year"],
    )
    op.create_index("ix_resources_sha256", "resources", ["sha256"])
    op.create_index("ix_resources_title", "resources", ["title"])
    op.create_table(
        "resource_tags",
        sa.Column(
            "resource_id",
            UUID,
            sa.ForeignKey("resources.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("tag", sa.String(), primary_key=True, nullable=False),
    )
    op.create_index("ix_resource_tags_tag", "resource_tags", ["tag"])
    op.create_table(
        "resource_flags",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("resource_id", UUID, sa.ForeignKey("resources.id"), nullable=False),
        sa.Column("reporter_id", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("resolved_by", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolved_at", TIMESTAMP, nullable=True),
    )
    op.create_table(
        "moderation_events",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("resource_id", UUID, sa.ForeignKey("resources.id"), nullable=False),
        sa.Column("actor_id", UUID, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "projects",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("owner_id", UUID, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("profile_id", UUID, sa.ForeignKey("report_profiles.id"), nullable=False),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("guide_id", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "project_shares",
        sa.Column(
            "project_id",
            UUID,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "guide_id",
            UUID,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("granted_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "report_revisions",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            UUID,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
        sa.UniqueConstraint("project_id", "number"),
    )
    op.create_table(
        "check_runs",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "revision_id",
            UUID,
            sa.ForeignKey("report_revisions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("profile_version", sa.Integer(), nullable=False),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "check_results",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "check_run_id",
            UUID,
            sa.ForeignKey("check_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rule_id", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("location_ref", sa.Text(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("fixable", sa.Boolean(), nullable=False),
    )
    op.create_index(
        "ix_check_results_check_run_id", "check_results", ["check_run_id"]
    )
    op.create_table(
        "fix_runs",
        sa.Column(
            "source_revision_id",
            UUID,
            sa.ForeignKey("report_revisions.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "output_revision_id",
            UUID,
            sa.ForeignKey("report_revisions.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("applied_rules_json", sa.JSON(), nullable=False),
    )
    op.create_table(
        "guide_comments",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            UUID,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("author_id", UUID, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "checklist_items",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            UUID,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("resolved_by", sa.String(), nullable=True),
        sa.Column("linked_rule_id", sa.String(length=3), nullable=True),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_index(
        "ix_checklist_items_project_status",
        "checklist_items",
        ["project_id", "status"],
    )
    op.create_table(
        "drafts",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            UUID,
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_key", sa.String(), nullable=False),
        sa.Column("input_text", sa.Text(), nullable=False),
        sa.Column("output_text", sa.Text(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )
    op.create_table(
        "pyq_questions",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column(
            "resource_id",
            UUID,
            sa.ForeignKey("resources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_ref", sa.String(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("marks", sa.Integer(), nullable=True),
        sa.Column("topic_id", UUID, sa.ForeignKey("topics.id"), nullable=True),
        sa.Column("review_status", sa.String(), nullable=False),
        sa.Column("reviewer_id", UUID, sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_table(
        "events",
        sa.Column("id", UUID, primary_key=True, nullable=False),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("props_json", sa.JSON(), nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("events")
    op.drop_table("pyq_questions")
    op.drop_index("ix_checklist_items_project_status", table_name="checklist_items")
    op.drop_table("drafts")
    op.drop_table("checklist_items")
    op.drop_table("guide_comments")
    op.drop_table("fix_runs")
    op.drop_index("ix_check_results_check_run_id", table_name="check_results")
    op.drop_table("check_results")
    op.drop_table("check_runs")
    op.drop_table("report_revisions")
    op.drop_table("project_shares")
    op.drop_table("projects")
    op.drop_table("moderation_events")
    op.drop_table("resource_flags")
    op.drop_index("ix_resource_tags_tag", table_name="resource_tags")
    op.drop_table("resource_tags")
    op.drop_index("ix_resources_title", table_name="resources")
    op.drop_index("ix_resources_sha256", table_name="resources")
    op.drop_index("ix_resources_subject_type_year", table_name="resources")
    op.drop_table("resources")
    op.drop_table("report_profiles")
    op.drop_table("user_roles")
    op.drop_table("users")
    op.drop_table("topics")
    op.drop_table("units")
    op.drop_table("subject_offerings")
    op.drop_table("subjects")
    op.drop_table("schemes")
    op.drop_table("programmes")
    op.drop_table("institutions")
