"""Alembic 031: A-MEM Zettelkasten associative memory network & CaMeL IFC capability audit table."""

from alembic import op

revision = "031"
down_revision = "030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE agent_memory
            ADD COLUMN IF NOT EXISTS keywords TEXT[] NOT NULL DEFAULT '{}'::text[],
            ADD COLUMN IF NOT EXISTS context_note TEXT NOT NULL DEFAULT '';

        CREATE TABLE IF NOT EXISTS agent_memory_link (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner TEXT NOT NULL,
            scope TEXT NOT NULL DEFAULT 'buyer',
            src_id UUID NOT NULL REFERENCES agent_memory(id) ON DELETE CASCADE,
            dst_id UUID NOT NULL REFERENCES agent_memory(id) ON DELETE CASCADE,
            relation TEXT NOT NULL DEFAULT 'ASSOCIATES',
            weight REAL NOT NULL DEFAULT 0.75,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (src_id, dst_id)
        );
        CREATE INDEX IF NOT EXISTS idx_memory_link_owner_src
            ON agent_memory_link(owner, scope, src_id);
        CREATE INDEX IF NOT EXISTS idx_memory_link_owner_dst
            ON agent_memory_link(owner, scope, dst_id);

        CREATE TABLE IF NOT EXISTS camel_policy_audit (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            owner TEXT NOT NULL DEFAULT '',
            tool_name TEXT NOT NULL,
            provenance TEXT NOT NULL DEFAULT 'TRUSTED_USER',
            allowed BOOLEAN NOT NULL DEFAULT TRUE,
            code TEXT NOT NULL DEFAULT 'ALLOW',
            violations JSONB NOT NULL DEFAULT '[]'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS idx_camel_audit_created
            ON camel_policy_audit(created_at DESC);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS camel_policy_audit;")
    op.execute("DROP TABLE IF EXISTS agent_memory_link;")
    op.execute(
        """
        ALTER TABLE agent_memory
            DROP COLUMN IF EXISTS context_note,
            DROP COLUMN IF EXISTS keywords;
        """
    )
