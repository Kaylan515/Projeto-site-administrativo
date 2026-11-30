from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import relationship

from app.database import Base


class Pendencia(Base):
    __tablename__ = "pendencias"
    __table_args__ = (Index("ix_pendencias_cliente_status", "cliente_id", "status"),)

    id = Column(Integer, primary_key=True)
    cliente_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    descricao = Column(String(150), nullable=False)
    centavos = Column(BigInteger, nullable=False)
    status = Column(String(20), nullable=False, default="aberta")
    criada_em = Column(DateTime, nullable=False, server_default=func.now())
    atualizada_em = Column(DateTime, nullable=False, server_default=func.now())

    cliente = relationship("Usuario")
