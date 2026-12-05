"""Verificador: diz-te exatamente o que falta ou está errado no .env.

    uv run python verificar.py

Testa cada credencial a sério (chama a Mistral, a Meta e o Gmail) e termina
com ✅ quando os agentes já podem arrancar.
"""

import os
import smtplib
import urllib.request
from pathlib import Path

CAMINHO_ENV = Path(__file__).resolve().parent / ".env"

ONDE_TIRAR = {
    "MISTRAL_API_KEY": "https://console.mistral.ai/api-keys",
    "WHATSAPP_TOKEN": "https://business.facebook.com/settings -> System users",
    "WHATSAPP_PHONE_NUMBER_ID": "https://developers.facebook.com -> tua app -> WhatsApp -> API Setup",
    "FACEBOOK_PAGE_TOKEN": "https://developers.facebook.com -> tua app -> Messenger -> Settings",
    "FACEBOOK_APP_SECRET": "https://developers.facebook.com -> tua app -> Settings -> Basic",
    "EMAIL_ADDRESS": "o teu Gmail",
    "EMAIL_APP_PASSWORD": "https://myaccount.google.com/apppasswords",
    "OWNER_WHATSAPP": "o teu número (ex.: 2449XXXXXXXX)",
}

RESULTADOS: list[tuple[str, bool, str]] = []


def _get(url: str, token: str = "") -> tuple[int, str]:
    pedido = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"} if token else {})
    with urllib.request.urlopen(pedido, timeout=15) as resposta:
        return resposta.status, resposta.read().decode("utf-8", "replace")


def _carregar_env() -> dict[str, str]:
    valores: dict[str, str] = {}
    if not CAMINHO_ENV.exists():
        return valores
    for linha in CAMINHO_ENV.read_text(encoding="utf-8").splitlines():
        if "=" in linha and not linha.startswith("#"):
            chave, _, valor = linha.partition("=")
            valores[chave.strip()] = valor.strip()
    return valores


def _registrar(nome: str, ok: bool, detalhe: str) -> None:
    RESULTADOS.append((nome, ok, detalhe))
    print(f"{'✅' if ok else '❌'} {nome}: {detalhe}")


def _verificar_mistral(env: dict[str, str]) -> None:
    chave = env.get("MISTRAL_API_KEY", "")
    if not chave:
        _registrar("MISTRAL_API_KEY", False, "falta — " + ONDE_TIRAR["MISTRAL_API_KEY"])
        return
    try:
        estado, _ = _get("https://api.mistral.ai/v1/models", chave)
        _registrar("MISTRAL_API_KEY", estado == 200, "válida e a funcionar" if estado == 200 else f"HTTP {estado}")
    except Exception as erro:
        _registrar("MISTRAL_API_KEY", False, f"recusada ({erro}) — confirma a chave ou os créditos")


def _verificar_whatsapp(env: dict[str, str]) -> None:
    token = env.get("WHATSAPP_TOKEN", "")
    phone = env.get("WHATSAPP_PHONE_NUMBER_ID", "")
    if not token or not phone:
        _registrar("WhatsApp", False, f"falta {'WHATSAPP_TOKEN' if not token else 'WHATSAPP_PHONE_NUMBER_ID'} — " + ONDE_TIRAR["WHATSAPP_TOKEN"])
        return
    try:
        estado, corpo = _get(f"https://graph.facebook.com/v21.0/{phone}", token)
        _registrar("WhatsApp", estado == 200, "token e número válidos" if estado == 200 else f"HTTP {estado}: {corpo[:120]}")
    except Exception as erro:
        _registrar("WhatsApp", False, f"falhou ({erro}) — token expirado ou sem permissões?")


def _verificar_messenger(env: dict[str, str]) -> None:
    token = env.get("FACEBOOK_PAGE_TOKEN", "")
    if not token:
        _registrar("Messenger", False, "FACEBOOK_PAGE_TOKEN falta — " + ONDE_TIRAR["FACEBOOK_PAGE_TOKEN"])
        return
    try:
        estado, corpo = _get("https://graph.facebook.com/v21.0/me", token)
        _registrar("Messenger", estado == 200, "token da página válido" if estado == 200 else f"HTTP {estado}: {corpo[:120]}")
    except Exception as erro:
        _registrar("Messenger", False, f"falhou ({erro})")


def _verificar_email(env: dict[str, str]) -> None:
    endereco = env.get("EMAIL_ADDRESS", "")
    senha = env.get("EMAIL_APP_PASSWORD", "")
    if not endereco or not senha:
        _registrar("Email", False, "opcional mas recomendado — " + ONDE_TIRAR["EMAIL_APP_PASSWORD"])
        return
    try:
        with smtplib.SMTP(env.get("SMTP_HOST", "smtp.gmail.com"), int(env.get("SMTP_PORT", "587")), timeout=15) as smtp:
            smtp.starttls()
            smtp.login(endereco, senha)
        _registrar("Email", True, f"{endereco} autenticado com sucesso")
    except Exception as erro:
        _registrar("Email", False, f"login falhou ({erro}) — usaste a senha de APLICAÇÃO (16 letras), não a senha normal?")


def _verificar_dono(env: dict[str, str]) -> None:
    dono = env.get("OWNER_WHATSAPP", "")
    ok = bool(dono) and dono.replace(" ", "").startswith("244") and len(dono.replace(" ", "")) >= 12
    _registrar("OWNER_WHATSAPP", ok, f"{dono} (recebes os pagamentos aqui)" if ok else "define o TEU número em formato 2449XXXXXXXX")


def main() -> None:
    print("=" * 66)
    print("VERIFICADOR DOS AGENTES DANV")
    print("=" * 66)
    if not CAMINHO_ENV.exists():
        print("❌ Ainda não existe .env. Corre primeiro:  uv run python configurar.py")
        raise SystemExit(1)
    env = _carregar_env()
    _verificar_mistral(env)
    _verificar_whatsapp(env)
    _verificar_messenger(env)
    _verificar_email(env)
    _verificar_dono(env)
    verify = env.get("WHATSAPP_VERIFY_TOKEN", "")
    if verify:
        print(f"\nℹ️  Nos webhooks da Meta usa este verify token: {verify}")
    print("\n" + "=" * 66)
    essenciais = ["MISTRAL_API_KEY", "WHATSAPP", "OWNER_WHATSAPP"]
    faltas = [r for r in RESULTADOS if not r[1] and r[0].split()[0] in essenciais]
    if faltas:
        print(f"⚠️  {len(faltas)} item(ns) essenciais por resolver. Corrige e volta a correr: uv run python verificar.py")
        raise SystemExit(1)
    print("🎉 TUDO CERTO. Arranca os agentes com:")
    print("   uv run --env-file .env python server.py")
    print("   e configura os webhooks da Meta (ver README.md, Fase 6).")


if __name__ == "__main__":
    main()
