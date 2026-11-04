"""Share the provider retry window across model callers."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("ALTER TABLE model_budget ADD COLUMN retry_at timestamptz")


def downgrade():
    op.drop_column("model_budget", "retry_at")
