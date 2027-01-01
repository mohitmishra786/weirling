"""Store the selection breakdown for each new edition."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("digests", sa.Column("coverage", JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("digests", "coverage")
