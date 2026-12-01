from app.models import categoria
from app.models import produto
from app.models import usuario
from app.models import movimentacao
from app.models import cliente
from app.models import venda
from app.models import armario
from app.models import pendencia
from app.models import password_reset
from app.models import cartao_salvo

# Importar ProdutoVariacao para registro no banco

# Gerar a migration:
# python -m alembic revision --autogenerate -m "Adicionar suporte a variações de produtos"

# Aplicar migração:
# python -m alembic upgrade head
