"""Retain the selected line as a lookup hint across turns and restarts."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("ALTER TABLE chat ADD COLUMN order_item_ref varchar(64)")


def downgrade():
    raise RuntimeError("禁止自动删除会话上下文")
