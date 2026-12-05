"""Consola do responsável: leads, pagamentos e aprovações pendentes.

Uso:
    python gestor.py leads
    python gestor.py lead "Ana Silva" 923456789 whatsapp "Design de logotipo"
    python gestor.py pagamentos
    python gestor.py pagar 1
    python gestor.py aprovacoes
"""

import json
import sys
from pathlib import Path

from rend import entregas

PASTA_DADOS = Path(__file__).resolve().parent / "rend" / "dados"
FICHEIRO_LEADS = PASTA_DADOS / "leads.json"
FICHEIRO_PAGAMENTOS = PASTA_DADOS / "pagamentos.json"
FICHEIRO_APROVACOES = PASTA_DADOS / "aprovacoes.json"


def _ler(caminho: Path, padrao: list) -> list:
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def _escrever(caminho: Path, dados: list) -> None:
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def listar_leads() -> None:
    leads = _ler(FICHEIRO_LEADS, [])
    if not leads:
        print("Sem leads registados.")
        return
    for lead in leads:
        estado = lead.get("estado", "aberto")
        print(
            f"#{lead['id']} [{estado}] {lead['nome']} — {lead['contacto']} ({lead.get('canal', '?')})"
            f" | interesse: {lead.get('servico_interesse') or '—'}"
        )


def adicionar_lead(nome: str, contacto: str, canal: str, servico: str = "") -> None:
    leads = _ler(FICHEIRO_LEADS, [])
    leads.append(
        {
            "id": len(leads) + 1,
            "nome": nome,
            "contacto": contacto,
            "canal": canal,
            "servico_interesse": servico,
            "notas": "",
            "estado": "aberto",
            "registado_em": "manual",
        }
    )
    _escrever(FICHEIRO_LEADS, leads)
    print(f"Lead #{len(leads)} registado: {nome} ({contacto}).")


def listar_pagamentos() -> None:
    pagamentos = _ler(FICHEIRO_PAGAMENTOS, [])
    if not pagamentos:
        print("Sem pagamentos registados.")
        return
    for p in pagamentos:
        print(f"#{p['id']} [{p['estado']}] {p['cliente']} — {p['servico']} — {p['valor_formatado']}")


def confirmar_pagamento(id_pagamento: int) -> None:
    pagamentos = _ler(FICHEIRO_PAGAMENTOS, [])
    for pagamento in pagamentos:
        if pagamento["id"] == id_pagamento:
            pagamento["estado"] = "recebido"
            _escrever(FICHEIRO_PAGAMENTOS, pagamentos)
            print(f"Pagamento #{id_pagamento} marcado como recebido.")
            libertadas = entregas.liberar_por_pagamento(id_pagamento)
            if libertadas:
                print(
                    "Entregas liberadas: "
                    + ", ".join(f"#{id}" for id in libertadas)
                    + " — o agente já pode enviar os ficheiros finais ao cliente."
                )
            return
    print(f"Pagamento #{id_pagamento} não encontrado.")


def listar_entregas() -> None:
    ficheiro = PASTA_DADOS / "entregas.json"
    lista = _ler(ficheiro, [])
    if not lista:
        print("Sem entregas registadas.")
        return
    for entrega in lista:
        print(
            f"#{entrega['id']} [{entrega['estado']}] {entrega['cliente']} — {entrega['servico']}"
            f" | pagamento: #{entrega['pagamento_id'] or '—'}"
        )


def listar_aprovacoes() -> None:
    aprovacoes = _ler(FICHEIRO_APROVACOES, [])
    if not aprovacoes:
        print("Sem aprovações pendentes.")
        return
    for i, aprovacao in enumerate(aprovacoes, 1):
        print(f"{i}. {aprovacao['titulo']}")
    print("Responde SIM ou NÃO no teu WhatsApp para decidir.")


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(1)
    comando = sys.argv[1]
    if comando == "leads":
        listar_leads()
    elif comando == "lead" and len(sys.argv) >= 5:
        adicionar_lead(sys.argv[2], sys.argv[3], sys.argv[4].lower(), sys.argv[5] if len(sys.argv) > 5 else "")
    elif comando == "pagamentos":
        listar_pagamentos()
    elif comando == "entregas":
        listar_entregas()
    elif comando == "pagar" and len(sys.argv) == 3:
        confirmar_pagamento(int(sys.argv[2]))
    elif comando == "aprovacoes":
        listar_aprovacoes()
    else:
        print(__doc__)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
