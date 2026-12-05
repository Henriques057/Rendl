"""Pesquisa web para prospecção de clientes (sem chave de API).

Usa os resultados HTML do DuckDuckGo e leitura simples de páginas.
Ferramentas só de leitura: servem para encontrar empresas e pessoas que
precisam dos serviços da DANV e para analisar o contexto de cada cliente.
"""

import re
import urllib.parse
import urllib.request

from mistralai import agents

USER_AGENT = "Mozilla/5.0 (compatible; DanvAgente/1.0)"
TIMEOUT_SEGUNDOS = 15


def _pedido(url: str, dados: dict | None = None) -> str:
    corpo = urllib.parse.urlencode(dados).encode() if dados else None
    pedido = urllib.request.Request(url, data=corpo, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_SEGUNDOS) as resposta:
        return resposta.read().decode("utf-8", errors="replace")


def _desembrulhar_link(href: str) -> str:
    if "uddg=" in href:
        query = urllib.parse.urlparse(href).query
        parametros = urllib.parse.parse_qs(query)
        if "uddg" in parametros:
            return parametros["uddg"][0]
    if href.startswith("//"):
        return "https:" + href
    return href


def _limpar(texto: str) -> str:
    texto = re.sub(r"<[^>]+>", "", texto)
    return re.sub(r"\s+", " ", texto).strip()


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def pesquisar_web(consulta: str, limite: int = 8) -> list[dict[str, str]]:
    """Pesquisa na web resultados para uma consulta (prospecção de clientes, análise de empresas, referências de mercado). Devolve títulos, links e resumos."""
    limite = max(1, min(limite, 15))
    try:
        html = _pedido("https://html.duckduckgo.com/html/", {"q": consulta})
    except Exception as erro:
        raise agents.ToolError(f"A pesquisa web falhou: {erro}") from erro
    resultados = []
    padrao = re.compile(
        r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
        r'(?:class="result__snippet"[^>]*>(.*?)</a>)?',
        re.DOTALL,
    )
    for correspondencia in padrao.finditer(html):
        link = _desembrulhar_link(correspondencia.group(1))
        titulo = _limpar(correspondencia.group(2))
        resumo = _limpar(correspondencia.group(3) or "")
        if titulo and link:
            resultados.append({"titulo": titulo, "link": link, "resumo": resumo})
        if len(resultados) >= limite:
            break
    if not resultados:
        raise agents.ToolError("A pesquisa não devolveu resultados. Reformula a consulta.")
    return resultados


FONTES_PEDIDOS = [
    '"{n}" site:linkedin.com/posts',
    '"{n}" site:facebook.com',
    '"{n}" site:tiktok.com',
    '"{n}" site:instagram.com',
    '"{n}" site:youtube.com',
    '"{n}" Angola OR Luanda',
    '"procuro" OR "preciso de" OR "à procura de" {n}',
]


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def pesquisar_pedidos(necessidade: str, limite: int = 10) -> list[dict[str, str]]:
    """Pesquisa na internet, em tempo real, pessoas e empresas a PEDIR exatamente esse tipo de serviço (posts no LinkedIn e Facebook, vídeos no YouTube, fóruns, classificados e páginas de negócios). necessidade descreve o serviço como o cliente o pediria, ex.: 'website para o meu restaurante' ou 'design de logotipo'. Devolve título, link, resumo e fonte."""
    limite = max(1, min(limite, 20))
    necessidade = necessidade.strip()
    if not necessidade:
        raise agents.ToolError("Diz que serviço procurar (ex.: 'website para restaurante').")
    vistos: set[str] = set()
    resultados: list[dict[str, str]] = []
    for modelo in FONTES_PEDIDOS:
        consulta = modelo.format(n=necessidade)
        try:
            achados = pesquisar_web(consulta, limite=5)
        except Exception:
            continue
        for achado in achados:
            if achado["link"] in vistos:
                continue
            vistos.add(achado["link"])
            dominio = urllib.parse.urlparse(achado["link"]).netloc
            resultados.append({**achado, "fonte": dominio})
            if len(resultados) >= limite:
                return resultados
    if not resultados:
        raise agents.ToolError(
            "Nenhum pedido público encontrado agora para essa necessidade. "
            "Experimenta outra formulação ou usa pesquisar_web com termos diferentes."
        )
    return resultados


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def ver_pagina(url: str, maximo_caracteres: int = 3000) -> dict[str, str]:
    """Lê o conteúdo textual de uma página web para analisar uma empresa ou serviço antes da abordagem."""
    if not url.startswith(("http://", "https://")):
        raise agents.ToolError("A URL deve começar por http:// ou https://.")
    try:
        html = _pedido(url)
    except Exception as erro:
        raise agents.ToolError(f"Não consegui abrir a página: {erro}") from erro
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    texto = _limpar(html)
    return {"url": url, "texto": texto[:maximo_caracteres]}
