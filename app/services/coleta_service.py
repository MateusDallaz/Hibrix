"""
Dia de coleta (RN12).

A transportadora não coleta aos sábados, domingos e feriados. O próximo dia
de coleta é o próximo dia útil depois de hoje. Os feriados nacionais e os de
Santa Catarina vêm da biblioteca holidays (Fraiburgo fica em SC). Feriado
municipal a biblioteca não conhece: nesse caso o usuário troca a data na T02.
"""
from datetime import timedelta

import holidays

from app.datas import hoje

UF_DA_LOJA = "SC"


def eh_dia_de_coleta(dia) -> bool:
    if dia.weekday() >= 5:  # 5 = sábado, 6 = domingo
        return False
    feriados = holidays.country_holidays("BR", subdiv=UF_DA_LOJA, years=dia.year)
    return dia not in feriados


def proximo_dia_coleta(a_partir_de=None):
    """Primeiro dia de coleta DEPOIS da data informada (padrão: hoje)."""
    dia = (a_partir_de or hoje()) + timedelta(days=1)
    while not eh_dia_de_coleta(dia):
        dia += timedelta(days=1)
    return dia
