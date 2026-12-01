from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.database import Base


class CartaoSalvo(Base):
    """Referência local do cartão; nunca guarda PAN completo ou CVV."""

    __tablename__ = "cartoes_salvos"

    id = Column(Integer, primary_key=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True)
    tipo = Column(String(10), nullable=False)
    bandeira = Column(String(30), nullable=False)
    titular = Column(String(100), nullable=False)
    ultimos_quatro = Column(String(4), nullable=False)
    validade = Column(String(5), nullable=False)
    criado_em = Column(DateTime, nullable=False, server_default=func.now())
