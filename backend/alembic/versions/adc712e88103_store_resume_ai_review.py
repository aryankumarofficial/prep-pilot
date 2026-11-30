"""Persist verified model reviews for uploaded resumes."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "adc712e88103"
down_revision = "94cf4cb08721"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("resumes", sa.Column("review", sa.JSON().with_variant(JSONB, "postgresql"), nullable=True))


def downgrade():
    op.drop_column("resumes", "review")
