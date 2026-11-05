"""Deduplicate complete operator commands, including their status and review decision."""

from alembic import op

revision = "009"
down_revision = "008"


def upgrade():
    op.execute("""CREATE TABLE ticket_command (
        ticket uuid NOT NULL REFERENCES ticket, command_key uuid NOT NULL, actor text NOT NULL,
        payload jsonb NOT NULL, created timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(ticket,command_key))""")


def downgrade():
    raise RuntimeError("保留客服操作审计记录")
