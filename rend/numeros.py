"""Número normalizado no formato internacional (Angola: +244)."""

import re

CODIGO_ANGOLA = "244"


def normalizar_numero(numero: str) -> str:
    digitos = re.sub(r"\D", "", numero)
    if digitos.startswith(CODIGO_ANGOLA):
        return digitos
    if len(digitos) == 9 and digitos[0] == "9":
        return CODIGO_ANGOLA + digitos
    return digitos
