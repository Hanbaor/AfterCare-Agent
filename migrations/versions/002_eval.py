from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute(
        "ALTER TABLE chat ADD COLUMN external_driver boolean NOT NULL DEFAULT false"
    )
    op.execute("""CREATE TABLE usage_attempt(id bigserial PRIMARY KEY,attempt_at timestamptz NOT NULL DEFAULT now(),
        task text,model text NOT NULL,tokens int NOT NULL,estimated boolean NOT NULL DEFAULT true,
        outcome text NOT NULL DEFAULT 'RESERVED')""")


def downgrade():
    raise RuntimeError("禁止自动删除运行记录")
