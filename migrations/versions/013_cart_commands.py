"""Durable, customer-authorized cart commands, scoped to identity and source."""

from alembic import op

revision = "013"
down_revision = "012"


def upgrade():
    op.execute("""CREATE TABLE cart_command (
      id uuid PRIMARY KEY, owner text NOT NULL, shop text NOT NULL,
      source_event bigint UNIQUE REFERENCES event(id), chat uuid REFERENCES chat(id),
      payload jsonb NOT NULL, receipt jsonb, created timestamptz NOT NULL DEFAULT now(),
      applied timestamptz
    )""")
    op.execute(
        "CREATE INDEX cart_command_scope ON cart_command(owner,shop,created DESC)"
    )


def downgrade():
    raise RuntimeError("不能自动删除购物车操作记录")
