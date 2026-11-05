"""Customer service conversations, concurrency control and explicit review disposition."""

from alembic import op

revision = "008"
down_revision = "007"


def upgrade():
    op.execute("""
    ALTER TABLE ticket ADD COLUMN category text NOT NULL DEFAULT 'GENERAL',
        ADD COLUMN item text, ADD COLUMN version integer NOT NULL DEFAULT 1,
        ADD COLUMN updated timestamptz NOT NULL DEFAULT now(),
        ADD COLUMN review_decision text CHECK (review_decision IN ('PENDING','ALLOW','DECLINE'));
    CREATE INDEX ticket_customer_idx ON ticket(owner,shop,updated DESC);
    CREATE INDEX ticket_review_idx ON ticket(shop,owner,item) WHERE category='RETURN_REVIEW';
    CREATE TABLE ticket_message (
        id bigserial PRIMARY KEY, ticket uuid NOT NULL REFERENCES ticket,
        message_key uuid NOT NULL, author text NOT NULL,
        role text NOT NULL CHECK(role IN ('customer','operator','system')),
        body text NOT NULL, created timestamptz NOT NULL DEFAULT now(),
        UNIQUE(ticket,message_key));
    CREATE INDEX ticket_message_thread_idx ON ticket_message(ticket,id);
    """)


def downgrade():
    raise RuntimeError("服务记录包含顾客与客服的对话，不执行自动删除")
