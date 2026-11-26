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
    # Situação de cadastros (campo ativo de fornecedores, produtos, usuários...)
    "ativo": "Ativo",
    "inativo": "Inativo",
}


def rotulo(codigo):
    """Texto de tela do código; se não estiver na lista, mostra o próprio código."""
    return ROTULOS.get(codigo, codigo)
