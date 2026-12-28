"""Add HippoRAG 2 Musical Gear Knowledge Graph edges, ACE evolving Playbook rules, and Letta Sleep-Time Compute logs."""

from alembic import op

revision = "030"
down_revision = "029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS gear_kg_edge (
            src_node TEXT NOT NULL,
            dst_node TEXT NOT NULL,
            relation TEXT NOT NULL,
            weight DOUBLE PRECISION NOT NULL DEFAULT 1.0,
            rationale TEXT NOT NULL DEFAULT '',
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (src_node, dst_node, relation)
        );
        CREATE INDEX IF NOT EXISTS idx_kg_src ON gear_kg_edge(src_node);
        CREATE INDEX IF NOT EXISTS idx_kg_dst ON gear_kg_edge(dst_node);

        CREATE TABLE IF NOT EXISTS ace_playbook_rule (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            scope TEXT NOT NULL DEFAULT 'buyer',
            category TEXT NOT NULL DEFAULT 'grounding',
            rule_key TEXT NOT NULL UNIQUE,
            rule_text TEXT NOT NULL,
            evidence_summary TEXT NOT NULL DEFAULT '',
            helpful_count INT NOT NULL DEFAULT 1,
            harmful_count INT NOT NULL DEFAULT 0,
            version INT NOT NULL DEFAULT 1,
            active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX IF NOT EXISTS idx_ace_playbook_scope_active
            ON ace_playbook_rule(scope, active, helpful_count DESC);

        CREATE TABLE IF NOT EXISTS sleep_compute_run (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            trigger_source TEXT NOT NULL DEFAULT 'manual',
            signals_analyzed INT NOT NULL DEFAULT 0,
            rules_added INT NOT NULL DEFAULT 0,
            rules_pruned INT NOT NULL DEFAULT 0,
            kg_edges_synced INT NOT NULL DEFAULT 0,
            summary TEXT NOT NULL DEFAULT '',
            elapsed_ms INT NOT NULL DEFAULT 0,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS sleep_compute_run;")
    op.execute("DROP TABLE IF EXISTS ace_playbook_rule;")
    op.execute("DROP TABLE IF EXISTS gear_kg_edge;")
