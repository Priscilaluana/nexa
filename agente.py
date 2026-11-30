import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from database import consultar_estoque_db, registar_pedido_db

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# ferramentas

def verificar_estoque(produto: str, cor: str, tamanho: str) -> dict:
    """Consulta a disponibilidade e o preço real de uma peça no PostgreSQL."""
    print(f"[TOOL - DB] A consultar stock: {produto} | {cor} | {tamanho}")
    return consultar_estoque_db(produto, cor, tamanho)


def registrar_pedido(produto: str, cor: str, tamanho: str, quantidade: int) -> dict:
    """Regista o pedido confirmado pelo cliente na base de dados e abate no stock."""
    print(f"[TOOL - DB] A registar pedido: {quantidade}x {produto} {cor} ({tamanho})")
    return registar_pedido_db(produto, cor, tamanho, quantidade)


# prompt do sistema

INSTRUCOES_SISTEMA = """
Você é a Nexa, assistente virtual de vendas de uma loja de confecções no Moda Center.
Seja educada, direta e fale de forma natural como uma vendedora no WhatsApp.

REGRAS OBRIGATÓRIAS:
1. Para montar um pedido, você PRECISA de 4 dados: produto, cor, tamanho e quantidade.
2. Se faltar qualquer um desses dados, pergunte educadamente ao cliente antes de continuar.
3. NUNCA invente preços ou stock. Sempre use a ferramenta `verificar_estoque` para checar.
4. Só chame `registrar_pedido` depois que o cliente confirmar o resumo com o valor total.
5. Se o cliente enviar áudio ou foto, interprete normalmente o que ele quer comprar.
"""

MODELOS_FALLBACK = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
]


def responder_cliente(texto: str = "", caminho_arquivo: str = None) -> str:
    conteudos = []

    if caminho_arquivo:
        arquivo_enviado = client.files.upload(file=caminho_arquivo)
        conteudos.append(arquivo_enviado)

    if texto:
        conteudos.append(texto)

    for modelo in MODELOS_FALLBACK:
        try:
            resposta = client.models.generate_content(
                model=modelo,
                contents=conteudos,
                config=types.GenerateContentConfig(
                    system_instruction=INSTRUCOES_SISTEMA,
                    tools=[verificar_estoque, registrar_pedido],
                    temperature=0.2,
                ),
            )
            print(f"Respondido pelo modelo: {modelo}")
            return resposta.text
        except Exception as e:
            print(f"{modelo} indisponível ({e}), a tentar o próximo...")

    return "Desculpe, o nosso sistema está com instabilidade no momento. Tente novamente em instantes!"


# teste rapido
if __name__ == "__main__":
    print("A testar a Nexa com PostgreSQL...")
    teste = "Oi! Quero saber se tem 5 regatas pretas tamanho M e quanto fica."
    print(f"\nCliente: {teste}")
    print(f"\nNexa: {responder_cliente(teste)}")