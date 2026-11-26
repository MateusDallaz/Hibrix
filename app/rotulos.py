"""
Texto de tela para os códigos gravados no banco.

O banco guarda códigos sem acento ("vendida_balcao") e a tela mostra o texto
bonito ("Vendida no balcão"), como combinado em app/models.py. Assim, mudar
um texto de tela nunca exige mexer nos dados já gravados.

No template:  {{ peca.status | rotulo }}
"""
ROTULOS = {
    # Status da peça (STATUS_PECA)
    "disponivel": "Disponível",
    "reservada": "Reservada",
    "enviada": "Enviada",
    "vendida_balcao": "Vendida no balcão",
    "avariada": "Avariada",
    "bloqueada": "Bloqueada",
    # Status da venda (STATUS_VENDA); "enviada" já está acima
    "pendente": "Pendente",
    "separada": "Separada",
    "pedida_fornecedor": "Pedida ao fornecedor",
    "cancelada": "Cancelada",
    "concluida": "Concluída",
    # Origem do envio (ORIGENS_ENVIO)
    "a_definir": "A definir",
    "interno": "Estoque interno",
    "drop": "Dropshipping",
    # Canal da venda (CANAIS_VENDA)
    "ml": "Mercado Livre",
    "balcao": "Balcão",
    # Origem da importação (ORIGENS_IMPORTACAO)
    "api": "API do Mercado Livre",
    "planilha": "Planilha",
    "manual": "Manual",
    # Condição na devolução (CONDICOES_DEVOLUCAO); "avariada" já está acima
    "apta": "Apta para venda",
    # RN38: o que aparece para quem não tem "ver previsões" (reservada,
    # avariada ou bloqueada viram só "Indisponível", sem o motivo)
    "indisponivel": "Indisponível",
    # Situação de cadastros (campo ativo de fornecedores, produtos, usuários...)
    "ativo": "Ativo",
    "inativo": "Inativo",
}


def rotulo(codigo):
    """Texto de tela do código; se não estiver na lista, mostra o próprio código."""
    return ROTULOS.get(codigo, codigo)


def moeda(valor):
    """
    Valor em reais no jeito brasileiro: 10216.77 → "R$ 10.216,77".
    O Python formata com vírgula no milhar e ponto no decimal ("10,216.77");
    aqui os dois são trocados.
    """
    texto = f"{valor or 0:,.2f}"
    return "R$ " + texto.replace(",", "_").replace(".", ",").replace("_", ".")
