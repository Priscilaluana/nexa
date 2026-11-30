import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


def obter_conexao():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)


def inicializar_banco():
    conn = obter_conexao()
    cur = conn.cursor()

    # tabela de produtos
    cur.execute("""
        CREATE TABLE IF NOT EXISTS produtos (
            id SERIAL PRIMARY KEY,
            nome VARCHAR(100) NOT NULL,
            cor VARCHAR(50) NOT NULL,
            tamanho VARCHAR(10) NOT NULL,
            preco NUMERIC(10, 2) NOT NULL,
            estoque INTEGER NOT NULL
        );
    """)

    # tabela de clientes
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id SERIAL PRIMARY KEY,
            telefone VARCHAR(30) UNIQUE NOT NULL,
            nome VARCHAR(100),
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # tabela de pedidos
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id SERIAL PRIMARY KEY,
            cliente_id INTEGER REFERENCES clientes(id),
            produto_id INTEGER REFERENCES produtos(id),
            quantidade INTEGER NOT NULL,
            valor_total NUMERIC(10, 2) NOT NULL,
            status VARCHAR(30) DEFAULT 'confirmado',
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # insere produtos iniciais se a tabela estiver vazia
    cur.execute("SELECT COUNT(*) AS total FROM produtos;")
    if cur.fetchone()["total"] == 0:
        produtos_iniciais = [
            ("regata", "preta", "M", 35.00, 20),
            ("regata", "branca", "P", 35.00, 15),
            ("vestido midi", "vermelho", "G", 85.00, 8),
        ]
        cur.executemany(
            "INSERT INTO produtos (nome, cor, tamanho, preco, estoque) VALUES (%s, %s, %s, %s, %s);",
            produtos_iniciais,
        )
        print("Produtos iniciais inseridos com sucesso!")

    conn.commit()
    cur.close()
    conn.close()
    print("Base de dados inicializada e ligada ao Neon!")


def consultar_estoque_db(produto: str, cor: str, tamanho: str) -> dict:
    conn = obter_conexao()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, nome, cor, tamanho, preco, estoque
        FROM produtos
        WHERE LOWER(nome) LIKE %s
          AND LOWER(cor) LIKE %s
          AND UPPER(tamanho) = %s
        LIMIT 1;
        """,
        (f"%{produto.lower()}%", f"%{cor.lower()[:4]}%", tamanho.upper()),
    )
    item = cur.fetchone()
    cur.close()
    conn.close()

    if item and item["estoque"] > 0:
        return {
            "disponivel": True,
            "produto_id": item["id"],
            "preco": float(item["preco"]),
            "estoque": item["estoque"],
        }
    return {"disponivel": False, "mensagem": "Peça não encontrada ou sem estoque."}


def registar_pedido_db(produto: str, cor: str, tamanho: str, quantidade: int, telefone: str = "teste_local") -> dict:
    conn = obter_conexao()
    cur = conn.cursor()

    # procura o produto
    cur.execute(
        """
        SELECT id, preco, estoque
        FROM produtos
        WHERE LOWER(nome) LIKE %s
          AND LOWER(cor) LIKE %s
          AND UPPER(tamanho) = %s
        LIMIT 1;
        """,
        (f"%{produto.lower()}%", f"%{cor.lower()[:4]}%", tamanho.upper()),
    )
    item = cur.fetchone()

    if not item or item["estoque"] < quantidade:
        cur.close()
        conn.close()
        return {"status": "erro", "mensagem": "Estoque insuficiente para concluir o pedido."}

    # garante que o cliente existe
    cur.execute(
        """
        INSERT INTO clientes (telefone, nome)
        VALUES (%s, %s)
        ON CONFLICT (telefone) DO UPDATE SET telefone = EXCLUDED.telefone
        RETURNING id;
        """,
        (telefone, "Cliente WhatsApp"),
    )
    cliente_id = cur.fetchone()["id"]

    valor_total = float(item["preco"]) * quantidade

    # regista o pedido e abate no estoque
    cur.execute(
        """
        INSERT INTO pedidos (cliente_id, produto_id, quantidade, valor_total, status)
        VALUES (%s, %s, %s, %s, 'confirmado')
        RETURNING id;
        """,
        (cliente_id, item["id"], quantidade, valor_total),
    )
    pedido_id = cur.fetchone()["id"]

    cur.execute(
        "UPDATE produtos SET estoque = estoque - %s WHERE id = %s;",
        (quantidade, item["id"]),
    )

    conn.commit()
    cur.close()
    conn.close()

    return {
        "status": "confirmado",
        "pedido_id": pedido_id,
        "valor_total": valor_total,
        "resumo": f"Pedido #{pedido_id}: {quantidade}x {produto} {cor} ({tamanho}) — Total: R$ {valor_total:.2f}",
    }


if __name__ == "__main__":
    inicializar_banco()