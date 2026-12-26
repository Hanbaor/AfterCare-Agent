"""Add user_favorite table for saved products and followed specialty shops."""

from alembic import op

revision = "024"
down_revision = "023"


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS user_favorite (
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            target_type text NOT NULL CHECK (target_type IN ('product', 'shop')),
            target_id text NOT NULL,
            created timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (owner, target_type, target_id)
        );
        CREATE INDEX IF NOT EXISTS user_favorite_owner_idx
            ON user_favorite(owner, target_type, created DESC);
        CREATE INDEX IF NOT EXISTS user_favorite_target_idx
            ON user_favorite(target_type, target_id);
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS user_favorite;")
