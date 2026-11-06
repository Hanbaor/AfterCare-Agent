"""Persist explicit UI intents and customer-owned response feedback."""

from alembic import op

revision = "012"
down_revision = "011"


def upgrade():
    op.execute("ALTER TABLE job ADD COLUMN customer_intent jsonb")
    op.execute("""CREATE TABLE chat_feedback(
        event_id bigint PRIMARY KEY REFERENCES event(id), owner text NOT NULL, shop text NOT NULL,
        rating smallint NOT NULL CHECK(rating IN (-1,1)), comment text NOT NULL DEFAULT '',
        updated timestamptz NOT NULL DEFAULT now())""")
    op.execute(
        "CREATE INDEX chat_feedback_scope ON chat_feedback(owner,shop,updated DESC)"
    )


def downgrade():
    raise RuntimeError("禁止自动删除顾客反馈和任务上下文")
