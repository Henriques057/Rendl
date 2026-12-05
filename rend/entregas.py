"""Gestão de entregas com restrição até ao pagamento.

O cliente vê apenas a prévia (imagem com marca de água, texto com excerto).
Os ficheiros finais só ficam acessíveis quando o pagamento é confirmado
(`gestor.py pagar <id>` liberta as entregas ligadas a esse pagamento).
A restrição é imposta no código — não depende do agente a cumprir.
"""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PASTA_DADOS = Path(__file__).resolve().parent / "dados"
FICHEIRO_ENTREGAS = PASTA_DADOS / "entregas.json"
PASTA_ENTREGAS = PASTA_DADOS / "entregas"

MARCA_PREVIA = "DANV - PREVIA - LIBERADO APOS PAGAMENTO"
LINHAS_EXCERTO = 40

EM_PRODUCAO = "em_producao"
PREVIEW_DISPONIVEL = "preview_disponivel"
EM_ALTERACAO = "em_alteracao"
LIBERADO = "liberado"

EXTENSOES_IMAGEM = {".png", ".jpg", ".jpeg", ".webp"}
EXTENSOES_TEXTO = {".txt", ".md", ".csv", ".html", ".css", ".js", ".py", ".json", ".xml", ".svg"}


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _carregar() -> list[dict]:
    if not FICHEIRO_ENTREGAS.exists():
        return []
    return json.loads(FICHEIRO_ENTREGAS.read_text(encoding="utf-8"))


def _guardar(entregas: list[dict]) -> None:
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    tmp = FICHEIRO_ENTREGAS.with_suffix(".tmp")
    tmp.write_text(json.dumps(entregas, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(FICHEIRO_ENTREGAS)


def _procurar(entrega_id: int) -> dict:
    for entrega in _carregar():
        if entrega["id"] == entrega_id:
            return entrega
    raise ValueError(f"Entrega #{entrega_id} não existe.")


def _atualizar(entrega: dict) -> None:
    entregas = _carregar()
    for i, atual in enumerate(entregas):
        if atual["id"] == entrega["id"]:
            entregas[i] = entrega
    _guardar(entregas)


def pasta_final(entrega_id: int) -> Path:
    return PASTA_ENTREGAS / str(entrega_id) / "final"


def pasta_preview(entrega_id: int) -> Path:
    return PASTA_ENTREGAS / str(entrega_id) / "preview"


def criar_entrega(
    servico: str,
    cliente: str,
    contacto: str,
    canal: str = "whatsapp",
    valor_kz: int | None = None,
    pagamento_id: int | None = None,
) -> dict:
    entregas = _carregar()
    entrega = {
        "id": len(entregas) + 1,
        "servico": servico,
        "cliente": cliente,
        "contacto": contacto,
        "canal": canal,
        "valor_kz": valor_kz,
        "pagamento_id": pagamento_id,
        "estado": EM_PRODUCAO,
        "ficheiros": [],
        "alteracoes": [],
        "criada_em": _agora_iso(),
        "liberada_em": None,
    }
    entregas.append(entrega)
    _guardar(entregas)
    pasta_final(entrega["id"]).mkdir(parents=True, exist_ok=True)
    return entrega


def registar_ficheiro(entrega_id: int, nome_ficheiro: str, conteudo: bytes | str) -> Path:
    """Guarda um ficheiro final da entrega (trabalho produzido pelo agente)."""
    _procurar(entrega_id)
    destino = pasta_final(entrega_id) / Path(nome_ficheiro).name
    destino.parent.mkdir(parents=True, exist_ok=True)
    modo = "wb" if isinstance(conteudo, bytes) else "w"
    destino.write_text(conteudo, encoding="utf-8") if modo == "w" else destino.write_bytes(conteudo)
    entrega = _procurar(entrega_id)
    if destino.name not in entrega["ficheiros"]:
        entrega["ficheiros"].append(destino.name)
        _atualizar(entrega)
    return destino


def registar_ficheiro_existente(entrega_id: int, caminho_origem: Path) -> Path:
    """Copia para a entrega um ficheiro já existente (ex.: design enviado pelo responsável)."""
    _procurar(entrega_id)
    destino = pasta_final(entrega_id) / Path(caminho_origem).name
    shutil.copy(caminho_origem, destino)
    entrega = _procurar(entrega_id)
    if destino.name not in entrega["ficheiros"]:
        entrega["ficheiros"].append(destino.name)
        _atualizar(entrega)
    return destino


def _marcar_imagem(caminho: Path, destino: Path) -> None:
    imagem = Image.open(caminho).convert("RGBA")
    camada = Image.new("RGBA", imagem.size, (0, 0, 0, 0))
    desenho = ImageDraw.Draw(camada)
    try:
        fonte = ImageFont.load_default(28)
    except TypeError:
        fonte = ImageFont.load_default()
    largura, altura = imagem.size
    passo_y = max(80, altura // 6)
    for y in range(-altura, altura * 2, passo_y):
        desenho.text((largura // 2, y), MARCA_PREVIA, font=fonte, fill=(255, 255, 255, 130), anchor="mm")
        desenho.text(
            (largura // 2 - largura // 3, y + passo_y // 2),
            MARCA_PREVIA,
            font=fonte,
            fill=(0, 0, 0, 90),
            anchor="mm",
        )
    Image.alpha_composite(imagem, camada).convert("RGB").save(destino)


def preparar_preview(entrega_id: int) -> dict:
    """Constrói as prévias restritas a partir dos ficheiros finais."""
    entrega = _procurar(entrega_id)
    final = pasta_final(entrega_id)
    preview = pasta_preview(entrega_id)
    if preview.exists():
        shutil.rmtree(preview)
    preview.mkdir(parents=True, exist_ok=True)
    resultado = []
    for nome in entrega["ficheiros"]:
        origem = final / nome
        if not origem.exists():
            resultado.append({"ficheiro": nome, "preview": None, "motivo": "ficheiro ausente"})
            continue
        extensao = origem.suffix.lower()
        if extensao in EXTENSOES_IMAGEM:
            destino = preview / f"previa_{origem.stem}{extensao}"
            _marcar_imagem(origem, destino)
            resultado.append({"ficheiro": nome, "preview": destino.name, "tipo": "imagem com marca de água"})
        elif extensao in EXTENSOES_TEXTO:
            linhas = origem.read_text(encoding="utf-8", errors="replace").splitlines()[:LINHAS_EXCERTO]
            destino = preview / f"previa_{nome}"
            aviso = f"--- {MARCA_PREVIA} --- excerto das primeiras {LINHAS_EXCERTO} linhas ---\n"
            destino.write_text(aviso + "\n".join(linhas), encoding="utf-8")
            resultado.append({"ficheiro": nome, "preview": destino.name, "tipo": f"excerto de {LINHAS_EXCERTO} linhas"})
        else:
            resultado.append(
                {
                    "ficheiro": nome,
                    "preview": None,
                    "tipo": "sem prévia automática",
                    "motivo": "mostre por descrição ao cliente; o ficheiro final só sai após o pagamento",
                }
            )
    entrega = _procurar(entrega_id)
    entrega["estado"] = PREVIEW_DISPONIVEL
    _atualizar(entrega)
    return {"entrega_id": entrega_id, "previas": resultado}


def registar_alteracao(entrega_id: int, pedido: str) -> dict:
    entrega = _procurar(entrega_id)
    entrega["estado"] = EM_ALTERACAO
    entrega["alteracoes"].append({"pedido": pedido, "em": _agora_iso(), "concluida": False})
    _atualizar(entrega)
    return entrega


def concluir_alteracao(entrega_id: int) -> dict:
    entrega = _procurar(entrega_id)
    for alteracao in entrega["alteracoes"]:
        if not alteracao["concluida"]:
            alteracao["concluida"] = True
    entrega["estado"] = PREVIEW_DISPONIVEL if entrega["ficheiros"] else EM_PRODUCAO
    _atualizar(entrega)
    return entrega


def liberar_por_pagamento(pagamento_id: int) -> list[int]:
    """Liberta as entregas ligadas a um pagamento confirmado. Devolve os ids libertados."""
    libertadas = []
    for entrega in _carregar():
        if entrega["pagamento_id"] == pagamento_id and entrega["estado"] != LIBERADO:
            entrega["estado"] = LIBERADO
            entrega["liberada_em"] = _agora_iso()
            _atualizar(entrega)
            libertadas.append(entrega["id"])
    return libertadas


def ficheiros_para_envio(entrega_id: int, final: bool) -> list[Path]:
    entrega = _procurar(entrega_id)
    if final:
        if entrega["estado"] != LIBERADO:
            raise PermissionError("Entrega ainda não liberada: o pagamento não foi confirmado.")
        return sorted(pasta_final(entrega_id).iterdir())
    return sorted(pasta_preview(entrega_id).iterdir())
