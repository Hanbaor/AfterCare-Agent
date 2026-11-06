"""Keep a definitively rejected cart command terminal across reloads."""

from alembic import op

revision = "014"
down_revision = "013"


def upgrade():
    op.execute("ALTER TABLE cart_command ADD COLUMN rejection text")


def downgrade():
    raise RuntimeError("不能删除购物车拒绝回执")
