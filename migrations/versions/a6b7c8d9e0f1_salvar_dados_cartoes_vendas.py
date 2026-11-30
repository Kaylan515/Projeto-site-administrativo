"""Salva bandeira, titular e validade dos cartões usados na venda."""

from alembic import op
import sqlalchemy as sa

revision = "a6b7c8d9e0f1"
down_revision = "f5a6b7c8d9e0"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("vendas", sa.Column("dados_cartoes", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("vendas", "dados_cartoes")
