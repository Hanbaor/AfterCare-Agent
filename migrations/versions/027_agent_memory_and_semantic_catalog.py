"""Add CoALA 3-tier bi-temporal agent_memory table and pgvector product_embedding table."""

from alembic import op

revision = "027"
down_revision = "026"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
        CREATE TABLE IF NOT EXISTS agent_memory (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            scope text NOT NULL DEFAULT 'buyer',
            tier text NOT NULL DEFAULT 'semantic',
            slot_key text NOT NULL DEFAULT '',
            content text NOT NULL,
            confidence real NOT NULL DEFAULT 0.85,
            access_count integer NOT NULL DEFAULT 1,
            last_accessed timestamptz NOT NULL DEFAULT now(),
            valid_from timestamptz NOT NULL DEFAULT now(),
            valid_to timestamptz,
            superseded_by uuid REFERENCES agent_memory(id) ON DELETE SET NULL,
            source_chat_id uuid,
            embedding vector(512),
            created timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_agent_memory_active
        ON agent_memory (owner, scope, tier) WHERE valid_to IS NULL
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_agent_memory_slot
        ON agent_memory (owner, scope, slot_key) WHERE valid_to IS NULL AND slot_key <> ''
    """)
    op.execute("""
        CREATE TABLE IF NOT EXISTS product_embedding (
            product_id bigint PRIMARY KEY,
            title text NOT NULL,
            brand text NOT NULL DEFAULT '',
            category text NOT NULL DEFAULT '',
            price_cents integer NOT NULL DEFAULT 0,
            text_doc text NOT NULL,
            tokens text[] NOT NULL DEFAULT '{}',
            embedding vector(512) NOT NULL,
            updated timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_product_embedding_tokens
        ON product_embedding USING gin (tokens)
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS product_embedding")
    op.execute("DROP TABLE IF EXISTS agent_memory")
