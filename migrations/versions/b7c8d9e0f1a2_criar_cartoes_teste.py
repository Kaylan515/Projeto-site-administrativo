"""Cria a tabela de cartões fictícios por cliente."""

from alembic import op
import sqlalchemy as sa

revision = "b7c8d9e0f1a2"
down_revision = "a6b7c8d9e0f1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cartoes_teste",
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("clientes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("perfil", sa.String(20), primary_key=True),
    )


def downgrade():
    op.drop_table("cartoes_teste")
