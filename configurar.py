"""Assistente de configuração: pergunta as credenciais e escreve o .env sozinho.

    uv run python configurar.py

Mostra os links exatos de onde tirar cada valor. Tudo o que só tu podes ter
(tuas contas, teus números) é perguntado aqui uma única vez.
"""

import secrets
from pathlib import Path

CAMINHO_ENV = Path(__file__).resolve().parent / ".env"

LINKS = {
    "MISTRAL_API_KEY": "https://console.mistral.ai/api-keys  (Create new key)",
    "WHATSAPP_TOKEN": "https://business.facebook.com/settings  (System users -> Generate token, permissoes whatsapp_business_messaging + whatsapp_business_management)",
    "WHATSAPP_PHONE_NUMBER_ID": "https://developers.facebook.com  (tua app -> WhatsApp -> API Setup -> Phone number ID)",
    "FACEBOOK_PAGE_TOKEN": "https://developers.facebook.com  (tua app -> Messenger -> Settings -> Access Tokens -> Generate token)",
    "FACEBOOK_APP_SECRET": "https://developers.facebook.com  (tua app -> Settings -> Basic -> App secret)",
    "EMAIL_APP_PASSWORD": "https://myaccount.google.com/apppasswords  (16 letras; exige verificacao em 2 passos ativa)",
}

MODELO = """MISTRAL_API_KEY={mistrAL}
WHATSAPP_TOKEN={wa_token}
WHATSAPP_PHONE_NUMBER_ID={wa_phone}
WHATSAPP_VERIFY_TOKEN={wa_verify}
FACEBOOK_PAGE_TOKEN={fb_token}
FACEBOOK_VERIFY_TOKEN={fb_verify}
FACEBOOK_APP_SECRET={fb_secret}
EMAIL_ADDRESS={email}
EMAIL_APP_PASSWORD={email_senha}
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
IMAP_HOST=imap.gmail.com
IMAP_POLL_SEGUNDOS=60
OWNER_WHATSAPP={dono_wa}
OWNER_EMAIL={dono_email}
"""

LIDOS: dict[str, str] = {}


def _valor(chave: str, titulo: str, padrao: str = "") -> str:
    existente = LIDOS.get(chave, "")
    if existente:
        sugestao = " (Enter para manter)"
        padrao = existente
    else:
        sugestao = f" (Enter para vazio{', predefinido: ' + padrao if padrao else ''})"
    print(f"\n--- {titulo}")
    if chave in LINKS:
        print(f"    Onde tirar: {LINKS[chave]}")
    resposta = input(f"    {chave}{sugestao}: ").strip()
    return resposta or padrao


def _ler_env_existente() -> None:
    if not CAMINHO_ENV.exists():
        return
    for linha in CAMINHO_ENV.read_text(encoding="utf-8").splitlines():
        if "=" in linha and not linha.startswith("#"):
            chave, _, valor = linha.partition("=")
            if valor.strip():
                LIDOS[chave] = valor.strip()


def main() -> None:
    print("=" * 66)
    print("CONFIGURADOR DOS AGENTES DANV")
    print("=" * 66)
    print("Responde às perguntas (cola os valores). O que já estiver")
    print("preenchido mantém-se se carregares só Enter.\n")
    _ler_env_existente()
    print("Primeiro cria a tua app na Meta: https://developers.facebook.com")
    print("-> Create App -> tipo Business -> nome DANV -> adiciona os produtos")
    print("   WhatsApp e Messenger. Depois volta aqui e cola os valores.\n")
    mistral = _valor("MISTRAL_API_KEY", "1/6 · Chave da Mistral (o cérebro dos agentes)")
    wa_token = _valor("WHATSAPP_TOKEN", "2/6 · Token do WhatsApp (System user)")
    wa_phone = _valor("WHATSAPP_PHONE_NUMBER_ID", "3/6 · Phone number ID do WhatsApp")
    fb_token = _valor("FACEBOOK_PAGE_TOKEN", "4/6 · Token da página (Messenger)")
    fb_secret = _valor("FACEBOOK_APP_SECRET", "5/6 · App secret (Messenger)")
    email = _valor("EMAIL_ADDRESS", "6/6 · Gmail dos agentes", "")
    email_senha = _valor("EMAIL_APP_PASSWORD", "6/6 · Senha de aplicação do Gmail")
    dono_wa = _valor("OWNER_WHATSAPP", "O TEU WhatsApp (recebes os pagamentos aqui)", LIDOS.get("OWNER_WHATSAPP", ""))
    if not dono_wa:
        dono_wa = input("    O teu número (ex.: 2449XXXXXXXX): ").strip()
    dono_email = LIDOS.get("OWNER_EMAIL", "") or email
    wa_verify = LIDOS.get("WHATSAPP_VERIFY_TOKEN") or "danv-wa-" + secrets.token_hex(4)
    fb_verify = LIDOS.get("FACEBOOK_VERIFY_TOKEN") or "danv-fb-" + secrets.token_hex(4)
    CAMINHO_ENV.write_text(
        MODELO.format(
            mistrAL=mistral,
            wa_token=wa_token,
            wa_phone=wa_phone,
            wa_verify=wa_verify,
            fb_token=fb_token,
            fb_verify=fb_verify,
            fb_secret=fb_secret,
            email=email,
            email_senha=email_senha,
            dono_wa=dono_wa,
            dono_email=dono_email,
        ),
        encoding="utf-8",
    )
    print("\n" + "=" * 66)
    print(f"✅ .env gravado em {CAMINHO_ENV}")
    print("=" * 66)
    print("\nGUARDA ESTES TOKENS DE VERIFICAÇÃO (vais repeti-los no painel da Meta):")
    print(f"  WhatsApp  -> WHATSAPP_VERIFY_TOKEN = {wa_verify}")
    print(f"  Messenger -> FACEBOOK_VERIFY_TOKEN = {fb_verify}")
    print("\nAgora testa se está tudo certo:")
    print("  uv run python verificar.py")
    print("\nE arranca os agentes:")
    print("  uv run --env-file .env python server.py")
    if CAMINHO_ENV.exists():
        try:
            CAMINHO_ENV.chmod(0o600)
        except OSError:
            pass


if __name__ == "__main__":
    main()
