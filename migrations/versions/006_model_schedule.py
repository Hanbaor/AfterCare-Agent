from alembic import op

revision = "006"
down_revision = "005"


def upgrade():
    op.execute("ALTER TABLE model_budget ADD COLUMN next_call_at timestamptz")


def downgrade():
    op.drop_column("model_budget", "next_call_at")
