"""Ferramentas do agente Negociador da DANV.

Todas correm no processo da aplicação (servidor webhooks ou script local).
As ferramentas de mensagem (enviar_whatsapp, enviar_messenger) estão sujeitas
a aprovação do responsável; as de entrega (enviar_*_whatsapp) só tocam
ficheiros registados e a restrição final é imposta no código (rend/entregas.py).
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mistralai import agents

from rend import entregas
from rend.catalogo import (
    DESCONTO_PADRAO,
    _CAMINHO_CATALOGO,
    calcular_preco_final,
    carregar_catalogo,
    formatar_kz,
    procurar_servico,
)
from rend.numeros import normalizar_numero
from rend.plataformas import (
    enviar_documento_whatsapp as _enviar_documento,
)
from rend.plataformas import (
    enviar_texto_messenger,
    enviar_texto_whatsapp,
    notificar_dono,
)

PASTA_DADOS = Path(__file__).resolve().parent / "dados"
FICHEIRO_LEADS = PASTA_DADOS / "leads.json"
FICHEIRO_PAGAMENTOS = PASTA_DADOS / "pagamentos.json"

PAGAMENTO_EM_ESPERA = "em_espera"
PAGAMENTO_RECEBIDO = "recebido"

FICHEIRO_ENVIOS = PASTA_DADOS / "envios.json"
CAPS_DIARIOS = {
    "email": int(os.environ.get("ENVIOS_EMAIL_DIA", "30")),
    "whatsapp": int(os.environ.get("ENVIOS_WHATSAPP_DIA", "10")),
    "messenger": int(os.environ.get("ENVIOS_MESSENGER_DIA", "10")),
}
MODO_AUTONOMO = os.environ.get("MODO_AUTONOMO", "1") != "0"


def autorizar_envio(canal: str) -> None:
    """Verifica e contabiliza o primeiro contacto de hoje num canal (limite de proteção contra bloqueio por spam)."""
    hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    registos = _ler_json(FICHEIRO_ENVIOS, [])
    do_dia = next((r for r in registos if r["data"] == hoje), None)
    if do_dia is None:
        do_dia = {"data": hoje, "email": 0, "whatsapp": 0, "messenger": 0}
        registos.append(do_dia)
    cap = CAPS_DIARIOS.get(canal, 10)
    if do_dia.get(canal, 0) >= cap:
        raise agents.ToolError(
            f"Limite diário de primeiros contactos por {canal} atingido ({cap}). "
            "Continua as conversas em curso e volta a abordar novos leads amanhã."
        )
    do_dia[canal] = do_dia.get(canal, 0) + 1
    _escrever_json(FICHEIRO_ENVIOS, registos)


def _ler_json(caminho, padrao: list) -> list:
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def _escrever_json(caminho, dados: list) -> None:
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(caminho)


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Catálogo e preços
# ---------------------------------------------------------------------------


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def consultar_preco(servico: str) -> dict[str, Any]:
    """Consulta o preço de um serviço do catálogo. Devolve o preço de referência, o desconto de 3% já aplicado e o preço final em Kwanzas (Kz)."""
    encontrado = procurar_servico(servico)
    if encontrado is None:
        nomes = ", ".join(s["nome"] for s in carregar_catalogo())
        raise agents.ToolError(f"Serviço não encontrado no catálogo. Serviços disponíveis: {nomes}.")
    final = calcular_preco_final(encontrado["preco_referencia_kz"])
    return {
        "servico": encontrado["nome"],
        "preco_referencia_kz": encontrado["preco_referencia_kz"],
        "desconto_aplicado": "3%",
        "preco_final_kz": final,
        "preco_final_formatado": formatar_kz(final),
        "unidade": encontrado["unidade"],
        "prazo_dias": encontrado["prazo_dias"],
        "inclui": encontrado["inclui"],
    }


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def listar_servicos() -> list[dict[str, Any]]:
    """Lista todos os serviços do catálogo com o preço final (desconto de 3% já aplicado) em Kwanzas (Kz)."""
    return [
        {
            "servico": s["nome"],
            "preco_final_kz": calcular_preco_final(s["preco_referencia_kz"]),
            "preco_final_formatado": formatar_kz(calcular_preco_final(s["preco_referencia_kz"])),
            "unidade": s["unidade"],
        }
        for s in carregar_catalogo()
    ]


@agents.tool
def registar_servico_sob_medida(
    nome: str,
    preco_referencia_kz: int,
    unidade: str,
    prazo_dias: int,
    inclui: list[str],
) -> dict[str, Any]:
    """Cria um serviço sob medida no catálogo, depois de analisar a necessidade do cliente. O preço de referência deve seguir a lógica dos serviços semelhantes do catálogo; o sistema aplica o desconto de 3% automaticamente."""
    if preco_referencia_kz <= 0:
        raise agents.ToolError("O preço de referência deve ser maior que zero.")
    catalogo = json.loads(_CAMINHO_CATALOGO.read_text(encoding="utf-8"))
    if any(s["nome"].lower() == nome.lower() for s in catalogo["servicos"]):
        raise agents.ToolError(f"Já existe um serviço chamado '{nome}'.")
    servico = {
        "id": "sob-medida-" + nome.lower().replace(" ", "-")[:40],
        "nome": nome,
        "preco_referencia_kz": preco_referencia_kz,
        "unidade": unidade,
        "prazo_dias": prazo_dias,
        "inclui": inclui,
    }
    catalogo["servicos"].append(servico)
    _CAMINHO_CATALOGO.write_text(
        json.dumps(catalogo, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    final = calcular_preco_final(preco_referencia_kz)
    return {
        "ok": True,
        "servico": nome,
        "preco_final_kz": final,
        "preco_final_formatado": formatar_kz(final),
        "desconto_aplicado": f"{DESCONTO_PADRAO:.0%}",
    }


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def listar_leads() -> list[dict[str, Any]]:
    """Lista os leads registados que continuam abertos (clientes potenciais — empresas ou particulares), com id, nome, contacto, canal e serviço de interesse."""
    return [lead for lead in _ler_json(FICHEIRO_LEADS, []) if lead.get("estado") != "encerrado"]


@agents.tool
def registar_lead(nome: str, contacto: str, canal: str, servico_interesse: str = "", notas: str = "") -> dict[str, Any]:
    """Regista um cliente potencial (lead) — empresa ou particular. canal é 'whatsapp', 'messenger' ou 'email'. contacto é o número de WhatsApp (formato internacional ou 9XX XXX XXX), o PSID do Messenger ou o endereço de email. Usa as notas para registar a necessidade observada."""
    canal = canal.lower()
    if canal not in ("whatsapp", "messenger", "email"):
        raise agents.ToolError("O canal deve ser 'whatsapp', 'messenger' ou 'email'.")
    leads = _ler_json(FICHEIRO_LEADS, [])
    lead = {
        "id": len(leads) + 1,
        "nome": nome,
        "contacto": contacto,
        "canal": canal,
        "servico_interesse": servico_interesse,
        "notas": notas,
        "registado_em": _agora_iso(),
    }
    leads.append(lead)
    _escrever_json(FICHEIRO_LEADS, leads)
    return {"ok": True, "lead_id": lead["id"]}


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def procurar_leads(consulta: str = "") -> list[dict[str, Any]]:
    """Procura leads registados por nome, contacto, serviço ou notas. Sem consulta, devolve todos."""
    leads = _ler_json(FICHEIRO_LEADS, [])
    if not consulta:
        return leads
    alvo = consulta.lower()
    return [
        lead
        for lead in leads
        if any(alvo in str(campo).lower() for campo in (lead.get("nome"), lead.get("contacto"), lead.get("servico_interesse"), lead.get("notas")))
    ]


@agents.tool
def encerrar_lead(lead_id: int, motivo: str) -> dict[str, Any]:
    """Encerra um lead depois de uma recusa definitiva: marca-o como 'encerrado' para o sistema nunca mais o abordar POR INICIATIVA DA DANV. Usa quando o cliente recusou o serviço e o serviço complementar."""
    leads = _ler_json(FICHEIRO_LEADS, [])
    for lead in leads:
        if lead["id"] == lead_id:
            lead["estado"] = "encerrado"
            lead["motivo_encerramento"] = motivo
            lead["encerrado_em"] = _agora_iso()
            _escrever_json(FICHEIRO_LEADS, leads)
            return {"ok": True, "lead_id": lead_id, "estado": "encerrado"}
    raise agents.ToolError(f"Lead #{lead_id} não encontrado.")


@agents.tool
def reabrir_lead(lead_id: int, motivo: str = "cliente voltou a contactar por iniciativa própria") -> dict[str, Any]:
    """Reabre um lead encerrado quando é ELE que volta a contactar a DANV por iniciativa própria. Depois de reaberto, atende-o normalmente e volta a poder receber propostas."""
    leads = _ler_json(FICHEIRO_LEADS, [])
    for lead in leads:
        if lead["id"] == lead_id:
            lead["estado"] = "aberto"
            lead["reaberto_em"] = _agora_iso()
            lead["motivo_reabertura"] = motivo
            _escrever_json(FICHEIRO_LEADS, leads)
            return {"ok": True, "lead_id": lead_id, "estado": "aberto"}
    raise agents.ToolError(f"Lead #{lead_id} não encontrado.")


# ---------------------------------------------------------------------------
# Entregas com restrição até ao pagamento
# ---------------------------------------------------------------------------


@agents.tool
def registar_entrega(servico: str, cliente: str, contacto: str, canal: str = "whatsapp", valor_kz: int = 0) -> dict[str, Any]:
    """Abre uma entrega para o trabalho que vais produzir para o cliente. Toda a produção (texto, código, conteúdo) vai para esta entrega com guardar_ficheiro_entrega. O cliente só recebe ficheiros finais após o pagamento."""
    entrega = entregas.criar_entrega(servico, cliente, contacto, canal, valor_kz or None)
    return {
        "ok": True,
        "entrega_id": entrega["id"],
        "estado": entrega["estado"],
        "nota": "Produz o trabalho com guardar_ficheiro_entrega; depois prepara a prévia com preparar_preview_entrega.",
    }


@agents.tool
def guardar_ficheiro_entrega(entrega_id: int, nome_ficheiro: str, conteudo: str) -> dict[str, Any]:
    """Guarda um ficheiro do trabalho produzido (texto, código, conteúdo, HTML/CSS, etc.) na entrega. O ficheiro fica restrito: o cliente só vê a prévia gerada por preparar_preview_entrega."""
    entregas.registar_ficheiro(entrega_id, nome_ficheiro, conteudo)
    return {"ok": True, "ficheiro": nome_ficheiro, "entrega_id": entrega_id}


@agents.tool
def preparar_preview_entrega(entrega_id: int) -> dict[str, Any]:
    """Gera as prévias restritas da entrega: imagens com marca de água DANV, textos com excerto limitado. Mostra estas prévias ao cliente — nunca os ficheiros finais."""
    return entregas.preparar_preview(entrega_id)


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def consultar_entrega(entrega_id: int) -> dict[str, Any]:
    """Consulta o estado de uma entrega (em_producao, preview_disponivel, em_alteracao, liberado). O ficheiro final só pode ser enviado com estado 'liberado' — depois do pagamento confirmado."""
    entrega = entregas._procurar(entrega_id)
    return {chave: entrega[chave] for chave in ("id", "servico", "cliente", "estado", "pagamento_id", "alteracoes")}


@agents.tool
def registar_alteracao(entrega_id: int, pedido: str) -> dict[str, Any]:
    """Regista uma alteração pedida pelo cliente ao trabalho. Depois refaz os ficheiros afetados com guardar_ficheiro_entrega (com cuidado para não estragar o resto) e gera nova prévia."""
    entregas.registar_alteracao(entrega_id, pedido)
    return {"ok": True, "estado": "em_alteracao", "nota": "Refaz os ficheiros e chama preparar_preview_entrega."}


@agents.tool
def enviar_preview_whatsapp(entrega_id: int, numero: str, legenda: str = "") -> dict[str, Any]:
    """Envia ao cliente as prévias restritas da entrega por WhatsApp (com marca de água / excerto). Use dentro da conversa com o cliente para mostrar o trabalho."""
    enviados = []
    for ficheiro in entregas.ficheiros_para_envio(entrega_id, final=False):
        resposta = _enviar_documento(normalizar_numero(numero), ficheiro, legenda=legenda)
        enviados.append(resposta.get("messages", [{}])[0].get("id", ""))
    return {"ok": True, "previas_enviadas": len(enviados)}


@agents.tool
def enviar_final_whatsapp(entrega_id: int, numero: str, legenda: str = "") -> dict[str, Any]:
    """Envia os ficheiros FINAIS da entrega por WhatsApp. Falha se o pagamento não estiver confirmado (entrega não liberada)."""
    try:
        ficheiros = entregas.ficheiros_para_envio(entrega_id, final=True)
    except PermissionError as erro:
        raise agents.ToolError(
            f"A entrega #{entrega_id} ainda não está liberada: o pagamento não foi confirmado. "
            "Mostre a prévia ao cliente e explique que o trabalho completo é entregue logo após o pagamento."
        ) from erro
    enviados = []
    for ficheiro in ficheiros:
        resposta = _enviar_documento(normalizar_numero(numero), ficheiro, legenda=legenda)
        enviados.append(resposta.get("messages", [{}])[0].get("id", ""))
    return {"ok": True, "finais_enviados": len(enviados)}


# ---------------------------------------------------------------------------
# Pagamento — momento em que o responsável entra no processo
# ---------------------------------------------------------------------------


@agents.tool
def abrir_pagamento(cliente: str, servico: str, canal: str = "whatsapp", entrega_id: int = 0) -> dict[str, Any]:
    """Abre o processo de pagamento quando o cliente quer fechar. Liga a entrega (entrega_id) para ela ser liberada automaticamente quando o pagamento for confirmado. Continua a atender o cliente normalmente; nunca peças dados de pagamento."""
    preco = consultar_preco(servico)
    pagamentos = _ler_json(FICHEIRO_PAGAMENTOS, [])
    pagamento = {
        "id": len(pagamentos) + 1,
        "cliente": cliente,
        "servico": preco["servico"],
        "valor_kz": preco["preco_final_kz"],
        "valor_formatado": preco["preco_final_formatado"],
        "canal": canal,
        "entrega_id": entrega_id or None,
        "estado": PAGAMENTO_EM_ESPERA,
        "aberto_em": _agora_iso(),
    }
    pagamentos.append(pagamento)
    _escrever_json(FICHEIRO_PAGAMENTOS, pagamentos)
    if entrega_id:
        entrega = entregas._procurar(entrega_id)
        entrega["pagamento_id"] = pagamento["id"]
        if entrega["valor_kz"] is None:
            entrega["valor_kz"] = preco["preco_final_kz"]
        entregas._atualizar(entrega)
    notificar_dono(
        f"💰 Pagamento pendente #{pagamento['id']}\n"
        f"Cliente: {cliente}\n"
        f"Serviço: {preco['servico']}\n"
        f"Valor: {preco['preco_final_formatado']}\n"
        f"Entrega: #{entrega_id or '—'}\n"
        f"Após receber, confirma: python gestor.py pagar {pagamento['id']}"
    )
    return {
        "ok": True,
        "pagamento_id": pagamento["id"],
        "entrega_id": entrega_id or None,
        "orientacao": (
            "Continue a atender o cliente normalmente. Confirme o serviço e o valor, "
            "e diga que o processo de pagamento já foi iniciado. O pagamento em si "
            "acontece fora da conversa — não peça dados de pagamento."
        ),
    }


# ---------------------------------------------------------------------------
# Mensagens
# ---------------------------------------------------------------------------


@agents.tool
def enviar_whatsapp(numero: str, mensagem: str) -> dict[str, Any]:
    """Envia o primeiro contacto por WhatsApp a um lead. numero em formato internacional (ex.: 2449XXXXXXXX) ou 9XX XXX XXX. Sujeito ao limite diário de segurança."""
    autorizar_envio("whatsapp")
    resposta = enviar_texto_whatsapp(normalizar_numero(numero), mensagem)
    return {"ok": True, "message_id": resposta.get("messages", [{}])[0].get("id", "")}


@agents.tool
def enviar_messenger(psid: str, mensagem: str) -> dict[str, Any]:
    """Envia o primeiro contacto por Facebook Messenger a um lead. psid é o ID da página do destinatário. Sujeito ao limite diário de segurança."""
    autorizar_envio("messenger")
    resposta = enviar_texto_messenger(psid, mensagem)
    return {"ok": True, "message_id": resposta.get("message_id", "")}


LINHA_OPT_OUT = "\n\n—\nSe preferir não receber mensagens da DANV, responda apenas com «Não quero» e não voltaremos a contactar."


@agents.tool
def enviar_email(destinatario: str, assunto: str, corpo: str) -> dict[str, Any]:
    """Envia o primeiro contacto por email a um lead. Tom adequado ao email: claro, estruturado e profissional. Sujeito ao limite diário de segurança; a linha de opt-out é acrescentada automaticamente."""
    from rend.correio import enviar_email as _enviar

    autorizar_envio("email")
    if "não quero" not in corpo.lower():
        corpo = corpo + LINHA_OPT_OUT
    id_mensagem = _enviar(destinatario, assunto, corpo)
    return {"ok": True, "message_id": id_mensagem}
