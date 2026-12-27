"""Add proactive agent notifications, price/stock watchlists, and Plan-Verify-Reflect critic audit log."""

from alembic import op

revision = "028"
down_revision = "027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS agent_notification (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'order_care',
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            link_url TEXT NOT NULL DEFAULT '',
            dedupe_key TEXT NOT NULL DEFAULT '',
            read_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS idx_agent_notif_owner_created
            ON agent_notification(owner, created_at DESC);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_notif_owner_dedupe
            ON agent_notification(owner, dedupe_key) WHERE dedupe_key <> '';

        CREATE TABLE IF NOT EXISTS price_stock_watch (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner TEXT NOT NULL,
            product_id BIGINT NOT NULL,
            product_name TEXT NOT NULL DEFAULT '',
            watch_type TEXT NOT NULL DEFAULT 'price_drop',
            target_price_cents BIGINT NOT NULL DEFAULT 0,
            active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE(owner, product_id)
        );
        CREATE INDEX IF NOT EXISTS idx_price_watch_owner
            ON price_stock_watch(owner, created_at DESC);

        CREATE TABLE IF NOT EXISTS agent_critic_audit (
            id BIGSERIAL PRIMARY KEY,
            owner TEXT NOT NULL DEFAULT '',
            surface TEXT NOT NULL DEFAULT 'buyer_chat',
            verdict TEXT NOT NULL DEFAULT 'PASS',
            issues JSONB NOT NULL DEFAULT '[]'::jsonb,
            latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS idx_critic_audit_created
            ON agent_critic_audit(created_at DESC);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS agent_critic_audit;")
    op.execute("DROP TABLE IF EXISTS price_stock_watch;")
    op.execute("DROP TABLE IF EXISTS agent_notification;")
