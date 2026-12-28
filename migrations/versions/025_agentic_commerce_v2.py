"""Add vision_inspection, a2a_negotiation (AP2 mandate), and guardrail_event tables."""

from alembic import op

revision = "025"
down_revision = "024"


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS vision_inspection (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            ticket_id uuid REFERENCES ticket(id) ON DELETE CASCADE,
            attachment_id uuid,
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            product_name text NOT NULL DEFAULT '',
            model text NOT NULL DEFAULT '',
            item_match text NOT NULL DEFAULT 'UNCLEAR',
            damage_detected boolean NOT NULL DEFAULT false,
            severity text NOT NULL DEFAULT 'NONE',
            findings jsonb NOT NULL DEFAULT '[]'::jsonb,
            policy_assessment text NOT NULL DEFAULT '',
            recommended_action text NOT NULL DEFAULT 'MANUAL_REVIEW',
            confidence real NOT NULL DEFAULT 0.0,
            created timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS vision_inspection_ticket_idx
            ON vision_inspection(ticket_id, created DESC);
        CREATE UNIQUE INDEX IF NOT EXISTS vision_inspection_attachment_uidx
            ON vision_inspection(attachment_id) WHERE attachment_id IS NOT NULL;

        CREATE TABLE IF NOT EXISTS a2a_negotiation (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            owner text NOT NULL REFERENCES account(name) ON DELETE CASCADE,
            store_id uuid NOT NULL REFERENCES merchant_store(id) ON DELETE CASCADE,
            order_ref text NOT NULL,
            order_sn text NOT NULL,
            product_name text NOT NULL,
            paid_cents bigint NOT NULL DEFAULT 0,
            issue_summary text NOT NULL,
            state text NOT NULL DEFAULT 'COUNTERED',
            mandate_id uuid NOT NULL,
            mandate_payload jsonb NOT NULL,
            mandate_sig text NOT NULL,
            messages jsonb NOT NULL DEFAULT '[]'::jsonb,
            resolution jsonb,
            created timestamptz NOT NULL DEFAULT now(),
            updated timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS a2a_negotiation_owner_idx
            ON a2a_negotiation(owner, updated DESC);
        CREATE INDEX IF NOT EXISTS a2a_negotiation_store_idx
            ON a2a_negotiation(store_id, updated DESC);

        CREATE TABLE IF NOT EXISTS guardrail_event (
            id bigserial PRIMARY KEY,
            owner text NOT NULL,
            surface text NOT NULL,
            category text NOT NULL,
            blocked boolean NOT NULL DEFAULT true,
            detail text NOT NULL DEFAULT '',
            created timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS guardrail_event_created_idx
            ON guardrail_event(created DESC);
    """)


def downgrade():
    op.execute("""
        DROP TABLE IF EXISTS guardrail_event;
        DROP TABLE IF EXISTS a2a_negotiation;
        DROP TABLE IF EXISTS vision_inspection;
    """)
