"""Add personal names to user profiles."""
from alembic import op
import sqlalchemy as sa


revision = "0003_user_names"
down_revision = "0002_multi_user_roles"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("first_name", sa.String(length=80), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(length=80), nullable=True))
    op.execute("UPDATE users SET first_name = 'Admins', last_name = NULL WHERE role = 'admin'")
    op.execute("UPDATE users SET first_name = 'Ankit', last_name = 'Yadav' WHERE username = 'Ankit.yadav'")


def downgrade():
    op.drop_column("users", "last_name")
    op.drop_column("users", "first_name")
