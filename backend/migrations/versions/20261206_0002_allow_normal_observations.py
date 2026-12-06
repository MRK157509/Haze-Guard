"""Allow normal GNSS observation records.

Revision ID: 20261206_0002
Revises: 20261122_0001
Create Date: 2026-12-06
"""

from alembic import op

revision = "20261206_0002"
down_revision = "20261122_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_gnss_observations_signal_type",
        "gnss_observations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_gnss_observations_signal_type",
        "gnss_observations",
        "signal_type IN ('normal', 'spoofing', 'jamming')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_gnss_observations_signal_type",
        "gnss_observations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_gnss_observations_signal_type",
        "gnss_observations",
        "signal_type IN ('spoofing', 'jamming')",
    )
