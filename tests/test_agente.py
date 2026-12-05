"""Testes do agente com modelo simulado (sem chave da Mistral real)."""

import asyncio
import importlib
import json

import pytest
from mistralai import agents

import rend.ferramentas as ferramentas
from rend.agente import agent


@pytest.fixture()
def sem_chave_real(monkeypatch):
    monkeypatch.setenv("MISTRAL_CLIENT_API_KEY", "dummy")
    monkeypatch.setenv("MISTRAL_API_KEY", "dummy")


def _scripted(passos):
    return agent.override(model=agents.testing.ScriptedModel(passos))


def _correr(teste, mensagem):
    async def correr():
        estado = await teste.run(mensagem)
        if estado.session_id:
            await teste.session(estado.session_id).cancel()
        return estado

    return asyncio.run(correr())


def test_modo_autonomo_envia_sem_aprovacao(sem_chave_real, monkeypatch, tmp_path):
    monkeypatch.setenv("MODO_AUTONOMO", "1")
    monkeypatch.setattr(ferramentas, "FICHEIRO_ENVIOS", tmp_path / "envios.json")
    teste = _scripted(
        [
            agents.testing.run_typescript(
                'await tools.client.enviar_whatsapp({ numero: "244923456789", mensagem: "ola" })'
            ),
            agents.testing.reply("Mensagem enviada."),
        ]
    )
    estado = _correr(teste, "Contacta o lead")
    assert not isinstance(estado, agents.Blocked)


def test_modo_aprovacoes_exige_decisao(monkeypatch, sem_chave_real):
    monkeypatch.setenv("MODO_AUTONOMO", "0")
    import rend.agente as modulo

    importlib.reload(modulo)
    try:
        teste = modulo.agent.override(
            model=agents.testing.ScriptedModel(
                [
                    agents.testing.run_typescript(
                        'await tools.client.enviar_whatsapp({ numero: "244923456789", mensagem: "ola" })'
                    ),
                    agents.testing.reply("Mensagem enviada."),
                ]
            )
        )
        estado = _correr(teste, "Contacta o lead")
        assert isinstance(estado, agents.Blocked)
        assert any(callback.kind == "approval" for callback in estado.callbacks)
    finally:
        monkeypatch.setenv("MODO_AUTONOMO", "1")
        importlib.reload(modulo)


def test_consulta_de_preco_corre_sem_aprovacao(sem_chave_real):
    teste = _scripted(
        [
            agents.testing.run_typescript(
                'JSON.stringify(await tools.client.consultar_preco({ servico: "logo-design" }))'
            ),
            agents.testing.reply("Preço consultado."),
        ]
    )
    estado = _correr(teste, "Quanto custa um logotipo?")
    assert isinstance(estado, agents.Completed)
    assert any(call.name == "client.consultar_preco" for call in estado.tool_calls)


def test_abrir_pagamento_regista_processo_com_desconto(sem_chave_real, monkeypatch, tmp_path):
    ficheiro = tmp_path / "pagamentos.json"
    monkeypatch.setattr(ferramentas, "FICHEIRO_PAGAMENTOS", ficheiro)
    teste = _scripted(
        [
            agents.testing.run_typescript(
                'JSON.stringify(await tools.client.abrir_pagamento({ cliente: "João", servico: "logo-design" }))'
            ),
            agents.testing.reply("Fica combinado."),
        ]
    )
    estado = _correr(teste, "Quero pagar o logotipo")
    assert isinstance(estado, agents.Completed)
    dados = json.loads(ficheiro.read_text(encoding="utf-8"))
    assert len(dados) == 1
    assert dados[0]["estado"] == "em_espera"
    assert dados[0]["valor_kz"] == 43_650
