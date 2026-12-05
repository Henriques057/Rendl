"""Canal de email (Gmail ou qualquer servidor SMTP/IMAP).

Envio por SMTP com senha de aplicação (Gmail: App Password). Leitura por IMAP:
busca mensagens não lidas, devolve-as e marca-as como lidas (evita duplicados).
Só biblioteca padrão. Credenciais sempre por variáveis de ambiente / Secrets.
"""

import email
import email.header
import imaplib
import os
import smtplib
from email.mime.text import MIMEText

SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
IMAP_HOST = os.environ.get("IMAP_HOST", "imap.gmail.com")
IMAP_PASTA = os.environ.get("IMAP_PASTA", "INBOX")


def email_configurado() -> bool:
    return bool(os.environ.get("EMAIL_ADDRESS") and os.environ.get("EMAIL_APP_PASSWORD"))


def _decodificar(parte) -> str:
    valor, codificacao = email.header.decode_header(parte)[0]
    if isinstance(valor, bytes):
        return valor.decode(codificacao or "utf-8", errors="replace")
    return valor


def _corpo_texto(mensagem) -> str:
    if mensagem.is_multipart():
        for parte in mensagem.walk():
            if parte.get_content_type() == "text/plain" and not parte.get("Content-Disposition"):
                return parte.get_payload(decode=True).decode(
                    parte.get_content_charset() or "utf-8", errors="replace"
                )
        return ""
    carga = mensagem.get_payload(decode=True)
    if carga is None:
        return str(mensagem.get_payload())
    return carga.decode(mensagem.get_content_charset() or "utf-8", errors="replace")


def enviar_email(destinatario: str, assunto: str, corpo: str) -> str:
    remetente = os.environ.get("EMAIL_ADDRESS")
    senha = os.environ.get("EMAIL_APP_PASSWORD")
    if not remetente or not senha:
        raise RuntimeError("Email não configurado: define EMAIL_ADDRESS e EMAIL_APP_PASSWORD.")
    mensagem = MIMEText(corpo, "plain", "utf-8")
    mensagem["From"] = remetente
    mensagem["To"] = destinatario
    mensagem["Subject"] = assunto
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as servidor:
        servidor.starttls()
        servidor.login(remetente, senha)
        servidor.send_message(mensagem)
    return mensagem["Message-ID"] or "enviado"


def ler_novos_emails(limite: int = 10) -> list[dict[str, str]]:
    """Busca até `limite` emails não lidos e marca-os como lidos."""
    remetente = os.environ.get("EMAIL_ADDRESS")
    senha = os.environ.get("EMAIL_APP_PASSWORD")
    if not remetente or not senha:
        return []
    caixa = imaplib.IMAP4_SSL(IMAP_HOST)
    try:
        caixa.login(remetente, senha)
        caixa.select(IMAP_PASTA)
        estado, dados = caixa.search(None, "UNSEEN")
        if estado != "OK":
            return []
        ids = dados[0].split()[-limite:]
        mensagens = []
        for id_mensagem in ids:
            estado, dados_mensagem = caixa.fetch(id_mensagem, "(RFC822)")
            if estado != "OK" or not dados_mensagem or dados_mensagem[0] is None:
                continue
            bruto = dados_mensagem[0][1]
            mensagem = email.message_from_bytes(bruto)
            mensagens.append(
                {
                    "de": _decodificar(mensagem.get("From", "")),
                    "assunto": _decodificar(mensagem.get("Subject", "(sem assunto)")),
                    "corpo": _corpo_texto(mensagem).strip(),
                    "responder_para": _decodificar(mensagem.get("Reply-To") or mensagem.get("From", "")),
                }
            )
            caixa.store(id_mensagem, "+FLAGS", "\\Seen")
        return [m for m in mensagens if m["corpo"]]
    finally:
        try:
            caixa.logout()
        except Exception:
            pass
