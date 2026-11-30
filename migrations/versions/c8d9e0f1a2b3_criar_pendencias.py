"""Cria pendências vinculadas às contas dos clientes."""

from alembic import op
import sqlalchemy as sa

revision = "c8d9e0f1a2b3"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "pendencias",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("descricao", sa.String(150), nullable=False),
        sa.Column("centavos", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("criada_em", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("atualizada_em", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_pendencias_cliente_status", "pendencias", ["cliente_id", "status"])


def downgrade():
    op.drop_index("ix_pendencias_cliente_status", table_name="pendencias")
    op.drop_table("pendencias")
