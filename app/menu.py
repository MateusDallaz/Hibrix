"""
Itens do menu lateral.

Cada item só aparece para quem tem a permissão dele (RN24). Esconder o item
é só para a tela ficar limpa: a proteção de verdade continua sendo o
exigir_permissao() na rota, porque qualquer um pode digitar o endereço.

Para colocar uma tela nova no menu, basta acrescentar uma linha em MENU.
A ordem da lista é a ordem que aparece na tela.
"""
from app.dependencias import tem_permissao

MENU = [
    # (área, título, endereço, permissões: basta ter UMA delas)
    ("Envios", "Envios de amanhã", "/envios", ["ver_envios"]),
    ("Vendas", "Vendas", "/vendas",
     ["sincronizar_vendas", "cadastrar_venda_manual", "alterar_status_venda"]),
    ("Estoque", "Estoque", "/estoque", ["ver_estoque"]),
    ("Estoque", "Registrar devolução", "/estoque/devolucao", ["registrar_devolucao"]),
    ("Cadastros", "Produtos", "/cadastros/produtos", ["gerenciar_produtos"]),
    ("Cadastros", "Fornecedores", "/cadastros/fornecedores", ["gerenciar_fornecedores"]),
    ("Administração", "Usuários", "/administracao/usuarios", ["gerenciar_usuarios"]),
    ("Administração", "Perfis", "/administracao/perfis", ["gerenciar_perfis"]),
    ("Administração", "Contas do ML", "/administracao/contas-ml", ["gerenciar_contas_ml"]),
]


def itens_do_menu(usuario):
    """
    Devolve só os itens que o usuário pode ver, agrupados por área:
        [("Envios", [{"titulo": ..., "url": ...}]), ("Estoque", [...])]
    """
    areas = {}  # o dicionário guarda a ordem em que as áreas aparecem
    for area, titulo, url, permissoes in MENU:
        if any(tem_permissao(usuario, p) for p in permissoes):
            areas.setdefault(area, []).append({"titulo": titulo, "url": url})
    return list(areas.items())
