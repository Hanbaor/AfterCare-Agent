"""Add mobile_refresh_token table for native App/Desktop Bearer JWT auth."""

from alembic import op

revision = "026"
down_revision = "025"


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS mobile_refresh_token (
            digest text PRIMARY KEY,
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            shop text NOT NULL DEFAULT 'mall',
            device_name text NOT NULL DEFAULT '',
            expires timestamptz NOT NULL,
            revoked boolean NOT NULL DEFAULT false,
            created timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_mobile_refresh_owner
        ON mobile_refresh_token (owner, revoked, expires)
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS mobile_refresh_token")
