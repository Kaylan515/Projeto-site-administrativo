"""Salva os últimos quatro dígitos dos cartões usados na venda."""

from alembic import op
import sqlalchemy as sa

revision = "f5a6b7c8d9e0"
down_revision = "e4f5a6b7c8d9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("vendas", sa.Column("finais_cartoes", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("vendas", "finais_cartoes")
