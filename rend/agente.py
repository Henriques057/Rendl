"""Montagem do agente Negociador da DANV, especialistas e política de permissões."""

import os

from mistralai import agents

from rend.ferramentas import (
    abrir_pagamento,
    consultar_entrega,
    consultar_preco,
    encerrar_lead,
    enviar_email,
    enviar_final_whatsapp,
    enviar_messenger,
    enviar_preview_whatsapp,
    enviar_whatsapp,
    guardar_ficheiro_entrega,
    listar_leads,
    listar_servicos,
    preparar_preview_entrega,
    procurar_leads,
    reabrir_lead,
    registar_alteracao,
    registar_entrega,
    registar_lead,
    registar_servico_sob_medida,
)
from rend.instrucoes import INSTRUCOES
from rend.pesquisa import pesquisar_pedidos, pesquisar_web, ver_pagina
from rend.especialistas import INSTRUCOES_ESTUDIO, INSTRUCOES_PROSPEKTOR

FERRAMENTAS_DE_ENVIO = [
    "client.enviar_whatsapp",
    "client.enviar_messenger",
    "client.enviar_email",
]

FERRAMENTAS_LIBERADAS = [
    "client.consultar_preco",
    "client.listar_servicos",
    "client.listar_leads",
    "client.procurar_leads",
    "client.registar_lead",
    "client.encerrar_lead",
    "client.reabrir_lead",
    "client.registar_servico_sob_medida",
    "client.registar_entrega",
    "client.guardar_ficheiro_entrega",
    "client.preparar_preview_entrega",
    "client.consultar_entrega",
    "client.registar_alteracao",
    "client.enviar_preview_whatsapp",
    "client.enviar_final_whatsapp",
    "client.abrir_pagamento",
    "client.pesquisar_web",
    "client.pesquisar_pedidos",
    "client.ver_pagina",
]

MODO_AUTONOMO = os.environ.get("MODO_AUTONOMO", "1") != "0"

politica = agents.PermissionPolicy(
    default="deny",
    rules=[
        agents.PermissionRule(tools=["agents.spawn"], decision="allow"),
        agents.PermissionRule(tools=FERRAMENTAS_LIBERADAS, decision="allow"),
        agents.PermissionRule(tools=FERRAMENTAS_DE_ENVIO, decision="allow" if MODO_AUTONOMO else "ask"),
    ],
)

prospektor = agents.Subagent(
    name="danv-prospektor",
    description=(
        "Caça clientes na internet em tempo real: pesquisa pedidos de serviços "
        "(LinkedIn, Facebook, YouTube, fóruns, classificados) e empresas com "
        "necessidades claras, e devolve leads qualificados com a proposta a fazer."
    ),
    instructions=INSTRUCOES_PROSPEKTOR,
    tools=[pesquisar_pedidos, pesquisar_web, ver_pagina, registar_lead, listar_leads],
    builtins=agents.Builtins(subagents=False),
)

estudio = agents.Subagent(
    name="danv-estudio",
    description=(
        "Estúdio de produção: cria o trabalho digital encomendado (textos, "
        "conteúdo, código, HTML/CSS, planos) dentro da entrega, com prévia "
        "restrita pronta a mostrar ao cliente."
    ),
    instructions=INSTRUCOES_ESTUDIO,
    tools=[
        registar_entrega,
        guardar_ficheiro_entrega,
        preparar_preview_entrega,
        consultar_entrega,
        registar_alteracao,
    ],
    builtins=agents.Builtins(subagents=False),
)

agent = agents.Agent(
    model="mistral-large-4",
    name="danv-negociador",
    instructions=INSTRUCOES,
    reasoning_effort="high",
    tools=[
        consultar_preco,
        listar_servicos,
        registar_servico_sob_medida,
        listar_leads,
        procurar_leads,
        registar_lead,
        encerrar_lead,
        reabrir_lead,
        registar_entrega,
        guardar_ficheiro_entrega,
        preparar_preview_entrega,
        consultar_entrega,
        registar_alteracao,
        enviar_preview_whatsapp,
        enviar_final_whatsapp,
        abrir_pagamento,
        pesquisar_web,
        pesquisar_pedidos,
        ver_pagina,
        enviar_whatsapp,
        enviar_messenger,
        enviar_email,
    ],
    permission_policy=politica,
    subagents=[prospektor, estudio],
)
