"""Add locally saved masked card references."""

from alembic import op
import sqlalchemy as sa


revision = "e1f2a3b4c5d6"
down_revision = "d9e0f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cartoes_salvos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("bandeira", sa.String(30), nullable=False),
        sa.Column("titular", sa.String(100), nullable=False),
        sa.Column("ultimos_quatro", sa.String(4), nullable=False),
        sa.Column("validade", sa.String(5), nullable=False),
        sa.Column("criado_em", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_cartoes_salvos_cliente_id", "cartoes_salvos", ["cliente_id"])


def downgrade():
    op.drop_index("ix_cartoes_salvos_cliente_id", table_name="cartoes_salvos")
    op.drop_table("cartoes_salvos")
