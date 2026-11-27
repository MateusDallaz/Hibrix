"""
Telas que podem ser a tela inicial de um perfil (RN47).

Cada tela diz o endereço e quais permissões dão acesso a ela (basta ter
uma). Quando um perfil é salvo, o sistema confere se a tela inicial
escolhida é uma tela que o próprio perfil consegue abrir; senão, o
usuário faria login e cairia direto num "acesso não permitido".

Quando uma tela nova ficar pronta (ex.: T03 Vendas), ela entra aqui.
"""
TELAS = {
    # código gravado em perfis.tela_inicial: dados da tela
    "envios": {"nome": "T02 Envios de amanhã", "url": "/envios",
               "permissoes": ["ver_envios"]},
    "vendas": {"nome": "T03 Vendas", "url": "/vendas",
               "permissoes": ["sincronizar_vendas", "cadastrar_venda_manual",
                              "alterar_status_venda"]},
    "estoque": {"nome": "T04 Estoque", "url": "/estoque",
                "permissoes": ["ver_estoque"]},
    "cadastros": {"nome": "T06 Cadastros", "url": "/cadastros",
                  "permissoes": ["gerenciar_produtos", "gerenciar_fornecedores"]},
    "administracao": {"nome": "T07 Administração", "url": "/administracao",
                      "permissoes": ["gerenciar_usuarios", "gerenciar_perfis",
                                     "gerenciar_contas_ml"]},
}


def url_da_tela(codigo):
    """Endereço da tela inicial; se o código for desconhecido, vai para o início."""
    tela = TELAS.get(codigo)
    return tela["url"] if tela else "/"


def tela_permitida(codigo, codigos_permissoes):
    """RN47: o perfil com estas permissões consegue abrir a tela?"""
    tela = TELAS.get(codigo)
    return tela is not None and any(p in codigos_permissoes for p in tela["permissoes"])
