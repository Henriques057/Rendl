"""Testes da restrição de entregas: prévia sim, final só após pagamento."""

import json

import pytest

from rend import entregas


@pytest.fixture()
def entrega_simples(monkeypatch, tmp_path):
    monkeypatch.setattr(entregas, "FICHEIRO_ENTREGAS", tmp_path / "entregas.json")
    monkeypatch.setattr(entregas, "PASTA_ENTREGAS", tmp_path / "ficheiros")
    entrega = entregas.criar_entrega(
        "Design de logotipo", "João", "244923456789", pagamento_id=None
    )
    return entrega


def test_entrega_nasce_restrita(entrega_simples):
    assert entrega_simples["estado"] == entregas.EM_PRODUCAO
    assert entrega_simples["liberada_em"] is None


def test_ficheiro_final_bloqueado_sem_pagamento(entrega_simples):
    entregas.registar_ficheiro(
        entrega_simples["id"], "logotipo.svg", "<svg>trabalho final</svg>"
    )
    with pytest.raises(PermissionError):
        entregas.ficheiros_para_envio(entrega_simples["id"], final=True)


def test_preview_de_texto_tem_excerto_e_aviso(entrega_simples):
    conteudo = "\n".join(f"linha {i}" for i in range(1, 101))
    entregas.registar_ficheiro(entrega_simples["id"], "plano.md", conteudo)
    resultado = entregas.preparar_preview(entrega_simples["id"])
    previa = resultado["previas"][0]
    assert previa["tipo"].startswith("excerto")
    texto = (entregas.pasta_preview(entrega_simples["id"]) / previa["preview"]).read_text()
    assert "PREVIA" in texto
    assert "linha 100" not in texto
    assert "linha 40" in texto


def test_preview_de_imagem_tem_marca_de_agua(entrega_simples, tmp_path):
    from PIL import Image

    imagem = Image.new("RGB", (600, 400), (30, 30, 30))
    origem = tmp_path / "logo.png"
    imagem.save(origem)
    entregas.registar_ficheiro_existente(entrega_simples["id"], origem)
    resultado = entregas.preparar_preview(entrega_simples["id"])
    previa = resultado["previas"][0]
    assert previa["tipo"] == "imagem com marca de água"
    previa_img = Image.open(entregas.pasta_preview(entrega_simples["id"]) / previa["preview"])
    assert previa_img.size == (600, 400)


def test_liberacao_via_pagamento_destrava_final(entrega_simples):
    entregas.registar_ficheiro(entrega_simples["id"], "entrega.txt", "trabalho completo")
    entrega = entregas._procurar(entrega_simples["id"])
    entrega["pagamento_id"] = 7
    entregas._atualizar(entrega)

    with pytest.raises(PermissionError):
        entregas.ficheiros_para_envio(entrega_simples["id"], final=True)

    libertadas = entregas.liberar_por_pagamento(7)
    assert libertadas == [entrega_simples["id"]]
    finais = entregas.ficheiros_para_envio(entrega_simples["id"], final=True)
    assert [f.name for f in finais] == ["entrega.txt"]


def test_alteracao_pausa_e_retoma(entrega_simples):
    entregas.registar_ficheiro(entrega_simples["id"], "trabalho.txt", "v1")
    entregas.preparar_preview(entrega_simples["id"])
    entrega = entregas.registar_alteracao(entrega_simples["id"], "mudar a cor")
    assert entrega["estado"] == entregas.EM_ALTERACAO
    entregas.registar_ficheiro(entrega_simples["id"], "trabalho.txt", "v2")
    entrega = entregas.concluir_alteracao(entrega_simples["id"])
    assert entrega["estado"] == entregas.PREVIEW_DISPONIVEL
    assert all(a["concluida"] for a in entrega["alteracoes"])


def test_servico_sob_medida_tem_desconto_de_3_por_cento(monkeypatch, tmp_path):
    from rend import ferramentas

    catalogo = tmp_path / "catalogo.json"
    catalogo.write_text(
        json.dumps(
            {"servicos": [{"id": "a", "nome": "A", "preco_referencia_kz": 1000, "unidade": "u", "prazo_dias": 1, "inclui": []}]},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(ferramentas, "_CAMINHO_CATALOGO", catalogo)
    resultado = ferramentas.registar_servico_sob_medida(
        nome="Gestao de anuncios",
        preco_referencia_kz=100_000,
        unidade="por mes",
        prazo_dias=30,
        inclui=["criacao de anuncios", "relatorio semanal"],
    )
    assert resultado["preco_final_kz"] == 97_000
    dados = json.loads(catalogo.read_text(encoding="utf-8"))
    assert any(s["nome"] == "Gestao de anuncios" for s in dados["servicos"])


def test_encerrar_lead_impede_nova_abordagem(monkeypatch, tmp_path):
    from rend import ferramentas

    ficheiro = tmp_path / "leads.json"
    monkeypatch.setattr(ferramentas, "FICHEIRO_LEADS", ficheiro)
    ferramentas.registar_lead(nome="Loja X", contacto="a@x.ao", canal="email")
    ferramentas.encerrar_lead(lead_id=1, motivo="recusou o servico e o complemento")
    abertos = ferramentas.listar_leads()
    assert abertos == []
    todos = ferramentas.procurar_leads()
    assert todos[0]["estado"] == "encerrado"


def test_correio_extrai_corpo_e_cabecalhos():
    from email.message import EmailMessage

    from rend import correio

    mensagem = EmailMessage()
    mensagem["From"] = "Cliente <cliente@exemplo.ao>"
    mensagem["Subject"] = "Preciso de um website"
    mensagem.set_content("Bom dia, quanto custa um website?")
    corpo = correio._corpo_texto(mensagem)
    assert "website" in corpo


def test_limite_diario_de_envios_bloqueia(monkeypatch, tmp_path):
    from rend import ferramentas

    ficheiro = tmp_path / "envios.json"
    monkeypatch.setattr(ferramentas, "FICHEIRO_ENVIOS", ficheiro)
    monkeypatch.setattr(ferramentas, "CAPS_DIARIOS", {"email": 2})
    ferramentas.autorizar_envio("email")
    ferramentas.autorizar_envio("email")
    with pytest.raises(Exception, match="Limite diário"):
        ferramentas.autorizar_envio("email")
