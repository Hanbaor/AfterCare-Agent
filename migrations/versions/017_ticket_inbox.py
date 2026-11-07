"""Full-history scoped service inbox and substring search indexes."""

from alembic import op

revision = "017"
down_revision = "016"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX ticket_owner_created ON ticket(owner,shop,created DESC,id DESC)"
    )
    op.execute(
        "CREATE INDEX ticket_status_created ON ticket(status,created DESC,id DESC)"
    )
    op.execute(
        "CREATE INDEX ticket_subject_search ON ticket USING gin(subject gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX ticket_id_search ON ticket USING gin((id::text) gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX ticket_message_search ON ticket_message USING gin(body gin_trgm_ops)"
    )


def downgrade():
    for index in (
        "ticket_message_search",
        "ticket_id_search",
        "ticket_subject_search",
        "ticket_status_created",
        "ticket_owner_created",
    ):
        op.execute("DROP INDEX " + index)
    # pg_trgm may be shared with other application indexes; retain the extension.
