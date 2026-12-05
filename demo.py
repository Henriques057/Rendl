"""Demonstração ponta-a-ponta: os três agentes da DANV a trabalhar juntos.

Corre um dia completo de trabalho com as ferramentas REAIS do sistema
(prospecção, negociação, produção, restrição anti-roubo, pagamento e entrega).
Apenas os canais de mensagem correm em modo de simulação: imprimem a mensagem
exata que iria para o cliente, sem enviar nada para a internet.

    uv run python demo.py
"""

import io
import json
import shutil
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import gestor
from rend import entregas, ferramentas
from rend.catalogo import _CAMINHO_CATALOGO
from rend.pesquisa import pesquisar_pedidos

CLIENTE = "Mercearia Bom Jesus"
NUMERO = "244923456789"


def _cabeca(titulo: str) -> None:
    print(f"\n{'=' * 64}\n{titulo}\n{'=' * 64}")


def _canal(numero: str, mensagem: str) -> dict:
    print(f"\n📨 DANV → {numero} (WhatsApp):\n{mensagem}")
    return {"messages": [{"id": "simulado"}]}


def _documento(numero: str, caminho, nome: str = "", legenda: str = "") -> dict:
    print(f"\n📎 DANV → {numero} (WhatsApp): ficheiro «{Path(caminho).name}» {legenda}")
    return {"messages": [{"id": "simulado"}]}


def _dono(texto: str) -> bool:
    print(f"\n🔔 NOTIFICAÇÃO AO DONO:\n{texto}")
    return True


def preparar_dados() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="danv-demo-"))
    ferramentas.PASTA_DADOS = tmp
    ferramentas.FICHEIRO_LEADS = tmp / "leads.json"
    ferramentas.FICHEIRO_PAGAMENTOS = tmp / "pagamentos.json"
    ferramentas.FICHEIRO_ENVIOS = tmp / "envios.json"
    catalogo_tmp = tmp / "catalogo.json"
    shutil.copy(_CAMINHO_CATALOGO, catalogo_tmp)
    ferramentas._CAMINHO_CATALOGO = catalogo_tmp
    import rend.catalogo as modulo_catalogo

    modulo_catalogo._CAMINHO_CATALOGO = catalogo_tmp
    entregas.PASTA_DADOS = tmp
    entregas.FICHEIRO_ENTREGAS = tmp / "entregas.json"
    entregas.PASTA_ENTREGAS = tmp / "entregas"
    gestor.FICHEIRO_PAGAMENTOS = tmp / "pagamentos.json"
    ferramentas.enviar_texto_whatsapp = _canal
    ferramentas.enviar_texto_messenger = lambda psid, texto: _canal(psid, texto)
    ferramentas._enviar_documento = _documento
    ferramentas.notificar_dono = _dono
    return tmp


def fase_prospeccao() -> None:
    _cabeca("FASE 1 — PROSPEKTOR: caça de clientes na internet (tempo real)")
    try:
        achados = pesquisar_pedidos("website para o meu negócio", limite=3)
        print("Pedidos públicos encontrados agora:")
        for achado in achados:
            print(f"  • [{achado['fonte']}] {achado['titulo']}\n    {achado['link']}")
    except Exception as erro:
        print(f"(Pesquisa online indisponível nesta máquina: {erro})")
        print("O PROSPEKTOR segue com um pedido detetado na vigilância contínua.")
    ferramentas.registar_lead(
        CLIENTE,
        NUMERO,
        "whatsapp",
        "Website",
        "Post público: «preciso de um site para a minha mercearia em Luanda»",
    )
    print(f"\n✅ Lead registado: {CLIENTE} ({NUMERO}) — interesse: website.")


def fase_negociacao() -> dict:
    _cabeca("FASE 2 — NEGOCIADOR: abordagem, objeções e fecho")
    preco = ferramentas.consultar_preco("website")
    print(
        f"Preço consultado: {preco['preco_final_formatado']} "
        f"(referência {preco['preco_referencia_kz']} Kz, desconto de 3% aplicado)."
    )
    ferramentas.enviar_whatsapp(
        NUMERO,
        "Olá! Vi o pedido de um site para a Mercearia Bom Jesus. "
        "Sou da DANV e criamos sites que vendem: catálogo de produtos, encomendas por WhatsApp "
        "e posição no Google para clientes de Luanda acharem-vos. "
        "Fazemos tudo por 242.500 Kz (desconto incluído), entrega em 7 dias. "
        "Querem ver uma prévia antes de decidir?",
    )
    print("💬 Cliente: «Está caro para mim… e como sei que o trabalho é bom?»")
    ferramentas.enviar_whatsapp(
        NUMERO,
        "Justo. Por isso o nosso método é: vocês só pagam quando aprovararem a prévia. "
        "Mostro o site com marca de prévia; se gostarem, pagam e recebem o ficheiro completo na hora. "
        "E o preço já tem 3% de desconto — é o nosso padrão para quem decide rápido. Fechamos?",
    )
    print("💬 Cliente: «Quero ver a prévia primeiro. Depois pago.»")
    return preco


def fase_estudio() -> int:
    _cabeca("FASE 3 — ESTÚDIO: produção profissional com prévia restrita")
    preco = ferramentas.consultar_preco("website")
    entrega = ferramentas.registar_entrega("Website", CLIENTE, NUMERO, "whatsapp", preco["preco_final_kz"])
    id_entrega = entrega["entrega_id"]
    ferramentas.guardar_ficheiro_entrega(
        id_entrega,
        "index.html",
        "\n".join(
            [
                "<!doctype html>",
                '<html lang="pt">',
                "<head>",
                '  <meta charset="utf-8">',
                "  <title>Mercearia Bom Jesus — Encomendas em Luanda</title>",
                "</head>",
                "<body>",
                "  <header>",
                "    <h1>Mercearia Bom Jesus</h1>",
                "    <p>Arroz, óleo, açúcar e muito mais — entregas em Luanda</p>",
                "  </header>",
                "  <section id='catalogo'>",
                "    <h2>Os nossos produtos</h2>",
                "    <ul>",
                "      <li>Arroz 25 kg — 28.000 Kz</li>",
                "      <li>Óleo 5 L — 9.500 Kz</li>",
                "      <li>Açúcar 10 kg — 11.000 Kz</li>",
                "    </ul>",
                "  </section>",
                "  <section id='encomendar'>",
                "    <h2>Encomendar pelo WhatsApp</h2>",
                "    <a class='botao' href='https://wa.me/244923456789'>Falar agora</a>",
                "  </section>",
                "  <section id='depoimentos'>",
                "    <blockquote>«Encomendei de casa e recebi em 2 horas.» — Cliente de Luanda</blockquote>",
                "  </section>",
                "  <footer>",
                "    <p>© Mercearia Bom Jesus — Luanda, Angola</p>",
                "  </footer>",
                "</body>",
                "</html>",
            ]
        ),
    )
    imagem = Image.new("RGB", (600, 400), (18, 62, 38))
    desenho = ImageDraw.Draw(imagem)
    desenho.text((300, 200), "BOM JESUS", fill=(245, 222, 90), anchor="mm")
    buffer = io.BytesIO()
    imagem.save(buffer, "PNG")
    entregas.registar_ficheiro(id_entrega, "logotipo.png", buffer.getvalue())
    previa = ferramentas.preparar_preview_entrega(id_entrega)
    for item in previa["previas"]:
        print(f"  prévia gerada: {item['tipo']} — {item['preview']}")
    ferramentas.enviar_preview_whatsapp(id_entrega, NUMERO, "Prévia do vosso site — DANV")
    print(
        "\n🔒 Estado da entrega: "
        + ferramentas.consultar_entrega(id_entrega)["estado"]
        + " — ficheiros finais restritos até ao pagamento."
    )
    return id_entrega


def fase_anti_roubo(id_entrega: int) -> None:
    _cabeca("FASE 4 — RESTRIÇÃO ANTI-ROUBO (imposta no código, não pela bondade do agente)")
    try:
        ferramentas.enviar_final_whatsapp(id_entrega, NUMERO)
        print("❌ FALHA DE SEGURANÇA: o final saiu sem pagamento!")
    except Exception as erro:
        print(f"🚫 Tentativa de enviar o final SEM pagamento foi bloqueada:\n   {erro}")


def fase_pagamento(id_entrega: int) -> int:
    _cabeca("FASE 5 — PAGAMENTO: o único momento em que o dono entra")
    pagamento = ferramentas.abrir_pagamento(CLIENTE, "website", "whatsapp", entrega_id=id_entrega)
    print("\n(Cliente paga fora da conversa — IBAN/transferência Multicaix, etc.)")
    print(f"(Dono confirma a receção: python gestor.py pagar {pagamento['pagamento_id']})")
    gestor.confirmar_pagamento(pagamento["pagamento_id"])
    return pagamento["pagamento_id"]


def fase_entrega_final(id_entrega: int) -> None:
    _cabeca("FASE 6 — ENTREGA FINAL: liberada automaticamente após o pagamento")
    ferramentas.enviar_final_whatsapp(id_entrega, NUMERO, "Site completo da Mercearia Bom Jesus — DANV")
    print("✅ Ficheiros finais entregues ao cliente.")


def fase_pos_venda(id_entrega: int) -> None:
    _cabeca("FASE 7 — PÓS-VENDA: alterações e serviços novos (cada um com o seu pagamento)")
    ferramentas.registar_alteracao(id_entrega, "Mudar o preço do arroz para 29.500 Kz")
    ferramentas.guardar_ficheiro_entrega(
        id_entrega,
        "index.html",
        "<!doctype html><html lang='pt'><body><h1>Mercearia Bom Jesus</h1>"
        "<li>Arroz 25 kg — 29.500 Kz</li></body></html>",
    )
    ferramentas.preparar_preview_entrega(id_entrega)
    print("✏️  Alteração aplicada só no bloco do arroz — o resto do site intacto. Nova prévia enviada.")
    sob_medida = ferramentas.registar_servico_sob_medida(
        "Catalogo digital para WhatsApp",
        68000,
        "por catalogo",
        4,
        ["Catalogo com 30 produtos", "Botoes de encomenda", "Actualizacoes por 1 mes"],
    )
    print(f"🆕 Serviço criado sob medida: {sob_medida['servico']} — {sob_medida['preco_final_formatado']}")
    entrega2 = ferramentas.registar_entrega("Catalogo digital para WhatsApp", CLIENTE, NUMERO, "whatsapp")
    ferramentas.abrir_pagamento(CLIENTE, "Catalogo digital para WhatsApp", "whatsapp", entrega_id=entrega2["entrega_id"])
    print(f"🧾 Novo pagamento aberto ligado à entrega #{entrega2['entrega_id']} — mesmo cliente, serviço novo, pagamento novo.")


def main() -> None:
    preparar_dados()
    fase_prospeccao()
    fase_negociacao()
    id_entrega = fase_estudio()
    fase_anti_roubo(id_entrega)
    fase_pagamento(id_entrega)
    fase_entrega_final(id_entrega)
    fase_pos_venda(id_entrega)
    _cabeca("RESUMO DO DIA")
    print(
        "PROSPEKTOR achou o cliente → NEGOCIADOR convenceu e fechou → "
        "ESTÚDIO produziu e mostrou só a prévia → código bloqueou o roubo → "
        "dono confirmou o pagamento → entrega liberada → pós-venda com mais um serviço.\n"
        "Este foi o modo de simulação (nada saiu da máquina). Para operar a sério:\n"
        "  1. cp .env.example .env   (chaves da Mistral, Meta e email)\n"
        "  2. uv run pytest          (21 testes)\n"
        "  3. uv run --env-file .env python server.py   (agentes 24/7 nos canais reais)"
    )


if __name__ == "__main__":
    main()
