"""Regra de precos da agencia: desconto padrao de 3% sobre o preco de referencia."""

import json
from pathlib import Path

DESCONTO_PADRAO = 0.03

_CAMINHO_CATALOGO = Path(__file__).resolve().parent.parent / "catalogo.json"


def carregar_catalogo() -> list[dict]:
    dados = json.loads(_CAMINHO_CATALOGO.read_text(encoding="utf-8"))
    return dados["servicos"]


def calcular_preco_final(preco_referencia_kz: float, desconto: float = DESCONTO_PADRAO) -> int:
    if desconto < 0 or desconto > DESCONTO_PADRAO:
        raise ValueError(f"O desconto maximo permitido e {DESCONTO_PADRAO:.0%}.")
    return round(preco_referencia_kz * (1 - desconto))


def formatar_kz(valor: int) -> str:
    return f"{valor:,.0f} Kz".replace(",", " ")


def procurar_servico(nome_ou_id: str) -> dict | None:
    alvo = nome_ou_id.strip().lower()
    for servico in carregar_catalogo():
        if alvo in (servico["id"].lower(), servico["nome"].lower()):
            return servico
        if alvo in servico["nome"].lower():
            return servico
    return None
