"""Persist actionable rejection/reconciliation reasons alongside business state."""

from alembic import op

revision = "015"
down_revision = "014"


def upgrade():
    op.execute("ALTER TABLE action ADD COLUMN last_error jsonb")


def downgrade():
    raise RuntimeError("不自动删除行动失败证据")
