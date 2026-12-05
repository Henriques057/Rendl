"""Testes da regra de preços (desconto de 3%) e da normalização de números."""

import pytest

from rend.catalogo import (
    DESCONTO_PADRAO,
    calcular_preco_final,
    carregar_catalogo,
    formatar_kz,
    procurar_servico,
)
from rend.numeros import normalizar_numero


def test_desconto_padrao_e_3_por_cento():
    assert DESCONTO_PADRAO == 0.03


def test_preco_final_aplica_3_por_cento():
    assert calcular_preco_final(250_000) == 242_500
    assert calcular_preco_final(45_000) == 43_650
    assert calcular_preco_final(8_000) == 7_760


def test_preco_final_rejeita_desconto_maior_que_3_por_cento():
    with pytest.raises(ValueError):
        calcular_preco_final(100_000, desconto=0.05)


def test_formato_kz_usa_espacos():
    assert formatar_kz(242_500) == "242 500 Kz"


def test_catalogo_tem_servicos_com_campos_obrigatorios():
    servicos = carregar_catalogo()
    assert servicos, "o catálogo não pode ficar vazio"
    for servico in servicos:
        assert servico["nome"]
        assert servico["preco_referencia_kz"] > 0
        assert servico["unidade"]


def test_procurar_servico_por_id_e_por_nome():
    assert procurar_servico("logo-design") is not None
    assert procurar_servico("Design de logotipo") is not None
    assert procurar_servico("não existe") is None


def test_normalizar_numero_angolano():
    assert normalizar_numero("923456789") == "244923456789"
    assert normalizar_numero("+244 923 456 789") == "244923456789"
    assert normalizar_numero("244923456789") == "244923456789"
