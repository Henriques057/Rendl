"""Montagem do agente Negociador da DANV e da política de permissões."""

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
    registar_alteracao,
    registar_entrega,
    registar_lead,
    registar_servico_sob_medida,
)
from rend.instrucoes import INSTRUCOES
from rend.pesquisa import pesquisar_web, ver_pagina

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
    "client.ver_pagina",
]

politica = agents.PermissionPolicy(
    default="deny",
    rules=[
        agents.PermissionRule(tools=FERRAMENTAS_LIBERADAS, decision="allow"),
        agents.PermissionRule(tools=FERRAMENTAS_DE_ENVIO, decision="ask"),
    ],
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
        registar_entrega,
        guardar_ficheiro_entrega,
        preparar_preview_entrega,
        consultar_entrega,
        registar_alteracao,
        enviar_preview_whatsapp,
        enviar_final_whatsapp,
        abrir_pagamento,
        pesquisar_web,
        ver_pagina,
        enviar_whatsapp,
        enviar_messenger,
        enviar_email,
    ],
    permission_policy=politica,
)
