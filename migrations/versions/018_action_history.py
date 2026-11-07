"""Index scoped task history; preserve every action and original write outcome."""

from alembic import op

revision = "018"
down_revision = "017"


def upgrade():
    op.execute(
        "CREATE INDEX action_customer_history ON action(owner,shop,member,created DESC,id DESC)"
    )


def downgrade():
    op.execute("DROP INDEX action_customer_history")
