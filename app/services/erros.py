"""
Erros de regra de negócio, lançados pelos services e tratados nas rotas.

Por que uma classe própria? Para separar dois tipos de problema:
- ErroNegocio: o usuário pediu algo que a regra não permite (código
  repetido, excluir fornecedor com produtos...). A rota mostra a mensagem
  na tela e o usuário corrige.
- Qualquer outra exceção: é falha do sistema (banco fora do ar, bug).
  O transacao() desfaz tudo e o erro aparece como erro do servidor.
"""


class ErroNegocio(Exception):
    """
    mensagem: texto geral mostrado no topo da página
    erros:    erros por campo do formulário, ex.: {"nome": "Informe o nome."}
    """

    def __init__(self, mensagem, erros=None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.erros = erros or {}


class AcessoNegado(ErroNegocio):
    """
    O usuário tem a permissão da tela, mas a regra de nível não deixa fazer
    esta ação (RN42 a RN44): mexer no próprio perfil, ou em usuário/perfil
    de nível igual ou acima do seu. A rota responde 403 e registra no log
    de segurança (tabela de erros do planejamento).
    """


class RegistroNaoEncontrado(ErroNegocio):
    """O id pedido não existe no banco. A rota responde 404."""

    def __init__(self, mensagem="Registro não encontrado."):
        super().__init__(mensagem)
