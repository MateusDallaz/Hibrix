"""
Data e hora oficiais do Hibrix: sempre no horário de Brasília.

Por que não usar datetime.now() direto? Porque ele usa o relógio do
servidor, e servidores na nuvem (como a AlwaysData) costumam rodar em UTC,
3 horas à frente de Brasília. Às 21h da loja o servidor já estaria no dia
seguinte, e a lista "Envios de amanhã" mostraria o dia errado.

Os valores devolvidos não carregam o fuso (são "ingênuos"), porque as
colunas DateTime do MySQL também não guardam fuso. Todos os horários do
banco ficam, então, no horário de Brasília.
"""
from datetime import datetime
from zoneinfo import ZoneInfo  # no Windows precisa do pacote tzdata (requirements.txt)

FUSO_LOJA = ZoneInfo("America/Sao_Paulo")


def agora() -> datetime:
    """Data e hora atuais em Brasília."""
    return datetime.now(FUSO_LOJA).replace(tzinfo=None)


def hoje():
    """Data de hoje em Brasília."""
    return agora().date()
