"""Index current staff replies without scanning an entire long conversation."""

from alembic import op

revision = "016"
down_revision = "015"


def upgrade():
    op.execute(
        "CREATE INDEX ticket_message_role_latest ON ticket_message(ticket,role,id DESC)"
    )


def downgrade():
    op.execute("DROP INDEX ticket_message_role_latest")
