import os
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from agente import responder_cliente

load_dotenv()

app = FastAPI(title="Nexa - Agente de Vendas")

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")


class MensagemTeste(BaseModel):
    mensagem: str


async def enviar_mensagem_whatsapp(destinatario: str, texto: str):
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": destinatario,
        "type": "text",
        "text": {"body": texto},
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(url, headers=headers, json=payload)
        print(f"[Envio Meta] Status: {resp.status_code} | Resposta: {resp.text}")


# ROTA DE TESTE RÁPIDO 
@app.post("/testar")
async def testar_agente(payload: MensagemTeste):
    resposta = responder_cliente(texto=payload.mensagem)
    return {
        "cliente": payload.mensagem,
        "nexa": resposta,
    }


# VERIFICAÇÃO DO WEBHOOK 
@app.get("/webhook")
async def verificar_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Token de verificação inválido.")


# RECEBIMENTO E RESPOSTA REAL 
@app.post("/webhook")
async def receber_mensagem(request: Request):
    body = await request.json()

    try:
        entry = body["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]

        if "messages" in value:
            msg = value["messages"][0]
            remetente = msg["from"]
            tipo = msg["type"]

            if tipo == "text":
                texto_cliente = msg["text"]["body"]
                print(f"\n[WhatsApp - {remetente}]: {texto_cliente}")
                resposta = responder_cliente(texto=texto_cliente)
                print(f"[Nexa]: {resposta}")
                await enviar_mensagem_whatsapp(remetente, resposta)
                return {"status": "ok"}

    except (KeyError, IndexError):
        pass

    return {"status": "ignored"}