"""Shop onboarding, Agent grants and a record of permission changes."""
from alembic import op

revision = "019"
down_revision = "018"


def upgrade():
    op.execute("""
        CREATE TABLE merchant_store (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner text NOT NULL UNIQUE REFERENCES account(name),
            name text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 64),
            contact_email text NOT NULL,
            status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED')),
            shop text UNIQUE CHECK (shop IN ('mall','reference')),
            note text NOT NULL DEFAULT '',
            agent_requested_at timestamptz,
            agent_enabled boolean NOT NULL DEFAULT false,
            permissions text[] NOT NULL DEFAULT '{}',
            version integer NOT NULL DEFAULT 1,
            created timestamptz NOT NULL DEFAULT now(),
            CHECK ((status = 'APPROVED') = (shop IS NOT NULL)),
            CHECK (NOT agent_enabled OR (shop IS NOT NULL AND agent_requested_at IS NOT NULL))
        );

        CREATE TABLE merchant_audit (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            store_id uuid NOT NULL REFERENCES merchant_store(id),
            actor text NOT NULL REFERENCES account(name),
            kind text NOT NULL,
            details jsonb NOT NULL,
            created timestamptz NOT NULL DEFAULT now()
        );

        CREATE INDEX merchant_audit_store_order ON merchant_audit(store_id, id DESC);

        ALTER TABLE action ADD COLUMN initiated_by_agent boolean NOT NULL DEFAULT false;
    """)


def downgrade():
    op.execute("ALTER TABLE action DROP COLUMN initiated_by_agent")
    op.execute("DROP TABLE merchant_audit")
    op.execute("DROP TABLE merchant_store")
