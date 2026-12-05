"""Servidor de webhooks: interliga as contas de WhatsApp e Facebook aos agentes.

Recebe as mensagens dos clientes, mantém uma sessão do agente por conversa,
entrega a resposta na plataforma e faz a ligação com o responsável:
- aprovações de envio (prospeção) chegam ao WhatsApp do responsável, que
  responde SIM ou NÃO;
- pedidos de pagamento chegam ao mesmo número (via ferramenta abrir_pagamento).

Execução:
    uv run --env-file .env python server.py

Endpoints:
    GET  /webhook/whatsapp   (verificação da Meta)
    POST /webhook/whatsapp
    GET  /webhook/facebook   (verificação da Meta)
    POST /webhook/facebook
    GET  /saude
"""

import asyncio
import hashlib
import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mistralai import agents

from rend import correio
from rend.agente import agent
from rend.ferramentas import PASTA_DADOS
from rend.plataformas import (
    enviar_texto_messenger,
    enviar_texto_whatsapp,
    notificar_dono,
)
from rend.numeros import normalizar_numero

FICHEIRO_APROVACOES = PASTA_DADOS / "aprovacoes.json"

SESSOES: dict[str, object] = {}
CADEADOS: dict[str, asyncio.Lock] = {}
ASSUNTOS: dict[str, str] = {}
APROVACOES_PENDENTES: list[dict] = []
MENSAGENS_VISTAS: set[str] = set()

LOOP: asyncio.AbstractEventLoop | None = None


def carregar_env(caminho: str = ".env") -> None:
    ficheiro = Path(caminho)
    if not ficheiro.exists():
        return
    for linha in ficheiro.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip())


def guardar_aprovacoes() -> None:
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    FICHEIRO_APROVACOES.write_text(
        json.dumps(APROVACOES_PENDENTES, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _responder(canal: str, destinatario: str, texto: str) -> None:
    if not texto.strip():
        return
    if canal == "whatsapp":
        enviar_texto_whatsapp(normalizar_numero(destinatario), texto)
    elif canal == "messenger":
        enviar_texto_messenger(destinatario, texto)
    elif canal == "email":
        assunto = ASSUNTOS.get(f"email:{destinatario}", "DANV")
        if not assunto.lower().startswith("re:"):
            assunto = "Re: " + assunto
        correio.enviar_email(destinatario, assunto, texto)


def _registar_aprovacoes(estado: agents.Blocked, canal: str) -> None:
    for callback in estado.callbacks:
        if not isinstance(callback, agents.OpenApproval):
            continue
        aprovar = {
            "callback_id": callback.id,
            "session_id": estado.session_id,
            "turn_id": estado.turn_id,
            "titulo": callback.title,
            "canal": canal,
            "aberta_em": "agora",
        }
        APROVACOES_PENDENTES.append(aprovar)
    if APROVACOES_PENDENTES:
        guardar_aprovacoes()
        linhas = "\n".join(
            f"{i + 1}. {a['titulo']}" for i, a in enumerate(APROVACOES_PENDENTES)
        )
        notificar_dono(
            "⚠️ O agente precisa da tua aprovação para enviar:\n"
            f"{linhas}\n\nResponde SIM para aprovar ou NÃO para recusar."
        )


async def _correr_turno(canal: str, chave: str, mensagem: str) -> None:
    cadeado = CADEADOS.setdefault(chave, asyncio.Lock())
    async with cadeado:
        sessao = SESSOES.get(chave)
        if sessao is None:
            sessao = await agent.start_session()
            SESSOES[chave] = sessao
        try:
            estado = await sessao.run(f"[Canal: {canal}] {mensagem}")
        except Exception as erro:
            notificar_dono(f"❌ Erro no agente ({chave}): {erro}")
            return
    if isinstance(estado, agents.Blocked):
        _registar_aprovacoes(estado, canal)
    elif isinstance(estado, agents.Completed) and estado.text:
        _responder(canal, chave.split(":", 1)[1], estado.text)
    elif isinstance(estado, agents.Failed):
        notificar_dono(f"❌ O turno falhou ({chave}): {estado.text}")


async def _responder_aprovacao(aprovacao: dict, permitir: bool) -> None:
    APROVACOES_PENDENTES.remove(aprovacao)
    guardar_aprovacoes()
    sessao = agent.session(aprovacao["session_id"])
    turno = sessao.turn(aprovacao["turn_id"])
    if permitir:
        await turno.answer(aprovacao["callback_id"], agents.AllowApproval())
    else:
        await turno.answer(
            aprovacao["callback_id"],
            agents.DenyApproval(reason="O responsável não aprovou esta mensagem."),
        )
    estado = await turno.result()
    if isinstance(estado, agents.Completed) and estado.text:
        notificar_dono(f"Resultado do agente:\n{estado.text}")
    elif isinstance(estado, agents.Blocked):
        _registar_aprovacoes(estado, aprovacao["canal"])


async def tratar_mensagem_dono(texto: str) -> None:
    normalizado = texto.strip().lower()
    if APROVACOES_PENDENTES and normalizado in ("sim", "não", "nao", "aprovar", "rejeitar"):
        aprovacao = APROVACOES_PENDENTES[0]
        permitir = normalizado in ("sim", "aprovar")
        await _responder_aprovacao(aprovacao, permitir)
        return
    if APROVACOES_PENDENTES and normalizado[:4] in ("sim ", "não ", "nao "):
        partes = normalizado.split()
        if len(partes) == 2 and partes[1].isdigit():
            indice = int(partes[1]) - 1
            if 0 <= indice < len(APROVACOES_PENDENTES):
                await _responder_aprovacao(
                    APROVACOES_PENDENTES[indice], partes[0] == "sim"
                )
                return
    prompt = (
        "O responsável pediu: " + texto + "\n"
        "Executa o pedido. Se enviares mensagens a leads, usa as ferramentas de envio "
        "do canal certo; elas vão pedir a aprovação dele. Regista novos leads com "
        "registar_lead e encerra recusas definitivas com encerrar_lead."
    )
    await _correr_turno("dono", "dono", prompt)


class GestorWebhook(BaseHTTPRequestHandler):
    def log_message(self, formato: str, *args) -> None:
        print(f"[webhook] {formato % args}")

    def _json(self, codigo: int, dados) -> None:
        corpo = json.dumps(dados).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self) -> None:
        parametros = parse_qs(urlparse(self.path).query)
        if self.path.startswith("/saude"):
            self._json(200, {"ok": True})
            return
        modo = self.path.split("?")[0]
        if modo == "/webhook/whatsapp":
            token_esperado = os.environ.get("WHATSAPP_VERIFY_TOKEN", "")
        elif modo == "/webhook/facebook":
            token_esperado = os.environ.get("FACEBOOK_VERIFY_TOKEN", "")
        else:
            self._json(404, {"erro": "rota desconhecida"})
            return
        if parametros.get("hub.verify_token", [""])[0] == token_esperado and token_esperado:
            desafio = parametros.get("hub.challenge", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(desafio.encode("utf-8"))
        else:
            self._json(403, {"erro": "verify_token inválido"})

    def do_POST(self) -> None:
        comprimento = int(self.headers.get("Content-Length", 0))
        corpo = self.rfile.read(comprimento)
        if not self._assinatura_valida(corpo):
            self._json(403, {"erro": "assinatura inválida"})
            return
        try:
            dados = json.loads(corpo.decode("utf-8"))
        except json.JSONDecodeError:
            self._json(400, {"erro": "json inválido"})
            return
        eventos: list[tuple[str, str, str]] = []
        if self.path.startswith("/webhook/whatsapp"):
            eventos = _eventos_whatsapp(dados)
        elif self.path.startswith("/webhook/facebook"):
            eventos = _eventos_messenger(dados)
        for canal, remetente, texto in eventos:
            chave = f"{canal}:{remetente}"
            if canal == "whatsapp" and remetente == normalizar_numero(
                os.environ.get("OWNER_WHATSAPP", "")
            ):
                asyncio.run_coroutine_threadsafe(tratar_mensagem_dono(texto), LOOP)
            elif canal == "email" and remetente == os.environ.get("OWNER_EMAIL", ""):
                asyncio.run_coroutine_threadsafe(tratar_mensagem_dono(texto), LOOP)
            else:
                asyncio.run_coroutine_threadsafe(_correr_turno(canal, chave, texto), LOOP)
        self._json(200, {"recebido": True})

    def _assinatura_valida(self, corpo: bytes) -> bool:
        segredo = os.environ.get("FACEBOOK_APP_SECRET", "")
        if not segredo or not self.path.startswith("/webhook/facebook"):
            return True
        assinatura = self.headers.get("X-Hub-Signature-256", "")
        esperada = "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
        return hmac.compare_digest(assinatura, esperada)


def _eventos_whatsapp(dados: dict) -> list[tuple[str, str, str]]:
    eventos = []
    for entrada in dados.get("entry", []):
        for mudanca in entrada.get("changes", []):
            for mensagem in mudanca.get("value", {}).get("messages", []):
                if mensagem.get("type") != "text":
                    continue
                id_mensagem = mensagem.get("id", "")
                if id_mensagem in MENSAGENS_VISTAS:
                    continue
                MENSAGENS_VISTAS.add(id_mensagem)
                texto = mensagem.get("text", {}).get("body", "")
                if texto:
                    eventos.append(("whatsapp", mensagem.get("from", ""), texto))
    return eventos


def _eventos_messenger(dados: dict) -> list[tuple[str, str, str]]:
    eventos = []
    for entrada in dados.get("entry", []):
        for evento in entrada.get("messaging", []):
            mensagem = evento.get("message", {})
            if not mensagem or mensagem.get("is_echo"):
                continue
            texto = mensagem.get("text", "")
            remetente = evento.get("sender", {}).get("id", "")
            if texto and remetente:
                eventos.append(("messenger", remetente, texto))
    return eventos


def _eventos_email() -> list[tuple[str, str, str]]:
    eventos = []
    try:
        mensagens = correio.ler_novos_emails()
    except Exception as erro:
        print(f"[email] falha ao ler a caixa: {erro}")
        return eventos
    for mensagem in mensagens:
        remetente = mensagem["responder_para"].split()[-1].strip("<>")
        if not remetente or "@" not in remetente:
            continue
        ASSUNTOS[f"email:{remetente}"] = mensagem["assunto"]
        texto = mensagem["corpo"][:4000]
        if mensagem["assunto"] and mensagem["assunto"] != "(sem assunto)":
            texto = f"Assunto: {mensagem['assunto']}\n{texto}"
        eventos.append(("email", remetente, texto))
    return eventos


async def _ciclo_email() -> None:
    while True:
        await asyncio.sleep(int(os.environ.get("IMAP_POLL_SEGUNDOS", "60")))
        for canal, remetente, texto in _eventos_email():
            chave = f"{canal}:{remetente}"
            if remetente == os.environ.get("OWNER_EMAIL", ""):
                await tratar_mensagem_dono(texto)
            else:
                await _correr_turno(canal, chave, texto)


def main() -> None:
    global LOOP
    carregar_env()
    porta = int(os.environ.get("PORTA", "8080"))

    def _loop() -> None:
        global LOOP
        LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(LOOP)
        LOOP.run_forever()

    thread = threading.Thread(target=_loop, daemon=True)
    thread.start()

    if correio.email_configurado():
        asyncio.run_coroutine_threadsafe(_ciclo_email(), LOOP)
        print("Canal de email ativo: a ler novos emails por IMAP.")
    else:
        print("Canal de email inativo: define EMAIL_ADDRESS e EMAIL_APP_PASSWORD.")

    servidor = ThreadingHTTPServer(("0.0.0.0", porta), GestorWebhook)
    print(f"Servidor REND à escuta na porta {porta}.")
    print("Configura os webhooks da Meta para /webhook/whatsapp e /webhook/facebook.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        servidor.shutdown()


if __name__ == "__main__":
    main()
