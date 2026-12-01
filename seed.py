from app.database import SessionLocal, engine, Base
from app.models.usuario import Usuario
from app.models.categoria import Categoria
from app.models.produto import Produto
from app.models.armario import Armario
from app.auth import hash_senha

# Garante que as tabelas existem antes de inserir
Base.metadata.create_all(bind=engine)

# Usuários a criar — fácil de expandir conforme o projeto cresce
USUARIOS = [
    {
        "nome": "Admin do Sistema",
        "email": "admin@estoque.com",
        "senha": "admin123",
        "role": "admin",
    },
    {
        "nome": "Operador Padrão",
        "email": "operador@estoque.com",
        "senha": "operador123",
        "role": "operador",
    },
]

CATEGORIAS = ["Águas e isotônicos", "Refrigerantes", "Sucos e chás", "Energéticos", "Cervejas", "Vinhos", "Espumantes", "Destilados", "Licores e aperitivos"]
PRODUTOS = [
    ("Água mineral sem gás", 0.0, 0, "Garrafa 500 ml", "Águas e isotônicos", "uploads/catalogo/agua.svg"),
    ("Refrigerante de cola", 0.0, 0, "Lata 350 ml", "Refrigerantes", "uploads/catalogo/refrigerante.svg"),
    ("Suco de uva integral", 0.0, 0, "Garrafa 1 L", "Sucos e chás", "uploads/catalogo/suco.svg"),
    ("Energético tradicional", 0.0, 0, "Lata 250 ml", "Energéticos", "uploads/catalogo/energetico.svg"),
    ("Cerveja lager", 0.0, 0, "Lata 350 ml", "Cervejas", "uploads/catalogo/cerveja.svg"),
    ("Vinho tinto seco", 0.0, 0, "Garrafa 750 ml", "Vinhos", "uploads/catalogo/vinho.svg"),
    ("Espumante brut", 0.0, 0, "Garrafa 750 ml", "Espumantes", "uploads/catalogo/espumante.svg"),
    ("Destilado", 0.0, 0, "Garrafa 750 ml", "Destilados", "uploads/catalogo/destilado.svg"),
    ("Licor", 0.0, 0, "Garrafa 700 ml", "Licores e aperitivos", "uploads/catalogo/licor.svg"),
]
ARMARIOS = [(f"A{numero:02d}", "Bloco A - Térreo") for numero in range(1, 13)] + [(f"B{numero:02d}", "Bloco B - 1º andar") for numero in range(1, 13)]


def seed():
    db = SessionLocal()

    try:
        categorias = {}
        for nome in CATEGORIAS:
            categoria = db.query(Categoria).filter(Categoria.nome == nome).first()
            if not categoria:
                categoria = Categoria(nome=nome)
                db.add(categoria)
                db.flush()
            categorias[nome] = categoria

        for nome, preco, estoque, variacao, categoria_nome, imagem_path in PRODUTOS:
            if db.query(Produto).filter(Produto.nome == nome).first():
                continue
            db.add(Produto(
                nome=nome, preco=preco, estoque_atual=estoque, variacao=variacao,
                categoria_id=categorias[categoria_nome].id,
                imagem_path=imagem_path,
            ))

        for numero, localizacao in ARMARIOS:
            if not db.query(Armario).filter(Armario.numero == numero).first():
                db.add(Armario(numero=numero, localizacao=localizacao))
        for dados in USUARIOS:
            # Verifica se o usuário já existe para não duplicar ao rodar o script mais de uma vez
            existente = db.query(Usuario).filter(
                Usuario.email == dados["email"]
            ).first()

            if existente:
                print(f"[SKIP]  {dados['email']} — já existe no banco")
                continue

            usuario = Usuario(
                nome=dados["nome"],
                email=dados["email"],
                senha_hash=hash_senha(dados["senha"]),  # nunca salvar senha pura
                role=dados["role"],
            )

            db.add(usuario)
            print(f"[OK]    {dados['email']} criado com role '{dados['role']}'")

        db.commit()
        print("\nSeed concluído!")

    except Exception as e:
        db.rollback()  # desfaz tudo se algo der errado
        print(f"[ERRO] {e}")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
