"""Add user roles for multi-user support."""
from alembic import op
import sqlalchemy as sa


revision = "0002_multi_user_roles"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), server_default="user", nullable=False),
    )
    # The first account in the original single-user deployment becomes the
    # initial administrator. Existing files, folders, and sessions are intact.
    op.execute(
        "UPDATE users SET role = 'admin' WHERE id = "
        "(SELECT id FROM users ORDER BY created_at ASC, id ASC LIMIT 1)"
    )


def downgrade():
    op.drop_column("users", "role")
