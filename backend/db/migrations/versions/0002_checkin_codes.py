"""check-in codes for QR kiosk check-in

Adds ``users.checkin_code`` with a unique index and gives every existing person a code, so
QR check-in works on databases made before M9. Downgrade drops the column; no other data is
touched.

Revision ID: 3b1f0c2a9d47
Revises: d976d45e7efa
Create Date: 2026-12-12 18:00:00
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3b1f0c2a9d47"
down_revision: str | None = "d976d45e7efa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Kept here, not imported from the models, so this migration still runs now that 0003 has
# removed personal codes from the app.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_checkin_code() -> str:
    """Return a random code like ``RT-7KQ2-M9XD``."""
    chars = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    return f"RT-{chars[:4]}-{chars[4:]}"


def upgrade() -> None:
    """Add the column, fill it for existing rows, then index it.

    Skips the parts already there: an earlier Rally Together build could leave the column
    added but the revision not recorded when a later step failed.
    """
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if "checkin_code" not in {c["name"] for c in inspector.get_columns("users")}:
        with op.batch_alter_table("users") as batch:
            batch.add_column(sa.Column("checkin_code", sa.String(length=16), nullable=True))
    used = {code for (code,) in conn.execute(sa.text("SELECT checkin_code FROM users")) if code}
    rows = conn.execute(sa.text("SELECT id FROM users WHERE checkin_code IS NULL")).fetchall()
    for (user_id,) in rows:
        code = new_checkin_code()
        while code in used:
            code = new_checkin_code()
        used.add(code)
        conn.execute(
            sa.text("UPDATE users SET checkin_code = :c WHERE id = :i"), {"c": code, "i": user_id}
        )
    if "ix_users_checkin_code" not in {i["name"] for i in sa.inspect(conn).get_indexes("users")}:
        op.create_index("ix_users_checkin_code", "users", ["checkin_code"], unique=True)


def downgrade() -> None:
    """Remove the index and the column."""
    op.drop_index("ix_users_checkin_code", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("checkin_code")
