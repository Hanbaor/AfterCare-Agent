from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute(
        "ALTER TABLE job ADD COLUMN draft_reason_code text CHECK(draft_reason_code IN ('QUALITY','WRONG_ITEM','UNWANTED','OTHER'))"
    )


def downgrade():
    raise RuntimeError("禁止自动删除用户提交的原因")
