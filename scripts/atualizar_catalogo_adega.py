"""Atualiza o catalogo local inicial da Adega Vale Ambar uma unica vez."""

import sqlite3


CATEGORIAS = [
    "\u00c1guas e isot\u00f4nicos",
    "Refrigerantes",
    "Sucos e ch\u00e1s",
    "Energ\u00e9ticos",
    "Cervejas",
    "Vinhos",
    "Espumantes",
    "Destilados",
    "Licores e aperitivos",
]

PRODUTOS = [
    ("\u00c1gua mineral sem g\u00e1s", "Garrafa 500 ml", "\u00c1guas e isot\u00f4nicos", "agua.svg"),
    ("Refrigerante de cola", "Lata 350 ml", "Refrigerantes", "refrigerante.svg"),
    ("Suco de uva integral", "Garrafa 1 L", "Sucos e ch\u00e1s", "suco.svg"),
    ("Energ\u00e9tico tradicional", "Lata 250 ml", "Energ\u00e9ticos", "energetico.svg"),
    ("Cerveja lager", "Lata 350 ml", "Cervejas", "cerveja.svg"),
    ("Vinho tinto seco", "Garrafa 750 ml", "Vinhos", "vinho.svg"),
    ("Espumante brut", "Garrafa 750 ml", "Espumantes", "espumante.svg"),
    ("Destilado", "Garrafa 750 ml", "Destilados", "destilado.svg"),
    ("Licor", "Garrafa 700 ml", "Licores e aperitivos", "licor.svg"),
]


def main():
    connection = sqlite3.connect("estoque.db")
    try:
        with connection:
            ja_aplicado = connection.execute(
                "SELECT 1 FROM produtos WHERE imagem_path LIKE 'uploads/catalogo/%' LIMIT 1"
            ).fetchone()
            if ja_aplicado:
                print("Catalogo inicial da adega ja aplicado; nenhuma alteracao feita.")
                return

            # Preserve os produtos antigos; apenas desvincule-os das categorias removidas.
            connection.execute("UPDATE produtos SET categoria_id = NULL")
            connection.execute("DELETE FROM categorias")

            categoria_ids = {}
            for nome in CATEGORIAS:
                cursor = connection.execute(
                    "INSERT INTO categorias (nome, ativo) VALUES (?, 1)", (nome,)
                )
                categoria_ids[nome] = cursor.lastrowid

            for nome, variacao, categoria, imagem in PRODUTOS:
                if connection.execute(
                    "SELECT 1 FROM produtos WHERE nome = ?", (nome,)
                ).fetchone():
                    continue
                connection.execute(
                    """INSERT INTO produtos
                       (nome, preco, estoque_atual, variacao, ativo, imagem_path, categoria_id)
                       VALUES (?, 0, 0, ?, 1, ?, ?)""",
                    (nome, variacao, f"uploads/catalogo/{imagem}", categoria_ids[categoria]),
                )
    finally:
        connection.close()


if __name__ == "__main__":
    main()
