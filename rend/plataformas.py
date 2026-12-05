"""Clientes HTTP para o WhatsApp Business Cloud API e o Facebook Messenger Send API.

As credenciais vêm sempre de variáveis de ambiente / Secrets, nunca do código.
Sem credenciais, as funções de envio levantam RuntimeError: o agente
não consegue contactar ninguém até o responsável configurar a conta.
"""

import json
import os
import random as _random
import urllib.parse
import urllib.request
from pathlib import Path

GRAPH_API = "https://graph.facebook.com/v21.0"
TIMEOUT_SEGUNDOS = 15


def _post(url: str, corpo: dict, token: str) -> dict:
    pedido = urllib.request.Request(
        url,
        data=json.dumps(corpo).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_SEGUNDOS) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def whatsapp_configurado() -> bool:
    return bool(os.environ.get("WHATSAPP_TOKEN") and os.environ.get("WHATSAPP_PHONE_NUMBER_ID"))


def messenger_configurado() -> bool:
    return bool(os.environ.get("FACEBOOK_PAGE_TOKEN"))


def enviar_texto_whatsapp(numero: str, texto: str) -> dict:
    token = os.environ.get("WHATSAPP_TOKEN")
    phone_id = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")
    if not token or not phone_id:
        raise RuntimeError("WhatsApp não configurado: define WHATSAPP_TOKEN e WHATSAPP_PHONE_NUMBER_ID.")
    url = f"{GRAPH_API}/{phone_id}/messages"
    return _post(
        url,
        {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": numero,
            "type": "text",
            "text": {"preview_url": False, "body": texto},
        },
        token,
    )


def enviar_texto_messenger(psid: str, texto: str) -> dict:
    token = os.environ.get("FACEBOOK_PAGE_TOKEN")
    if not token:
        raise RuntimeError("Messenger não configurado: define FACEBOOK_PAGE_TOKEN.")
    url = f"{GRAPH_API}/me/messages?{urllib.parse.urlencode({'access_token': token})}"
    return _post(
        url,
        {"recipient": {"id": psid}, "messaging_type": "RESPONSE", "message": {"text": texto}},
        token,
    )


def enviar_documento_whatsapp(numero: str, caminho, nome: str = "", legenda: str = "") -> dict:
    """Envia um ficheiro por WhatsApp (carrega primeiro para a API de media da Meta)."""
    token = os.environ.get("WHATSAPP_TOKEN")
    phone_id = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")
    if not token or not phone_id:
        raise RuntimeError("WhatsApp não configurado: define WHATSAPP_TOKEN e WHATSAPP_PHONE_NUMBER_ID.")
    caminho = Path(caminho)
    if not caminho.exists():
        raise RuntimeError(f"Ficheiro não encontrado: {caminho}")
    fronteira = f"----DanvAgente{_random.getrandbits(64)}"
    partes = [
        f'--{fronteira}\r\nContent-Disposition: form-data; name="file"; filename="{caminho.name}"\r\n'
        f'Content-Type: application/octet-stream\r\n\r\n'.encode(),
        caminho.read_bytes(),
        f'\r\n--{fronteira}\r\nContent-Disposition: form-data; name="type"\r\n\r\napplication/octet-stream\r\n'.encode(),
        f'\r\n--{fronteira}\r\nContent-Disposition: form-data; name="messaging_product"\r\n\r\nwhatsapp\r\n'.encode(),
        f"\r\n--{fronteira}--\r\n".encode(),
    ]
    pedido = urllib.request.Request(
        f"{GRAPH_API}/{phone_id}/media",
        data=b"".join(partes),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={fronteira}",
        },
        method="POST",
    )
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_SEGUNDOS) as resposta:
        media = json.loads(resposta.read().decode("utf-8"))
    documento: dict = {"id": media["id"], "filename": nome or caminho.name}
    if legenda:
        documento["caption"] = legenda
    return _post(
        f"{GRAPH_API}/{phone_id}/messages",
        {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": numero,
            "type": "document",
            "document": documento,
        },
        token,
    )


def notificar_dono(texto: str) -> bool:
    """Envia um aviso ao WhatsApp do responsável. Devolve False se não estiver configurado."""
    dono = os.environ.get("OWNER_WHATSAPP")
    if not dono or not whatsapp_configurado():
        return False
    try:
        enviar_texto_whatsapp(dono, texto)
        return True
    except Exception:
        return False
