"""
Cria as tabelas do Hibrix e os dados iniciais.

Como rodar (na pasta raiz do projeto, com o .env preenchido):

    python -m scripts.criar_banco

O que ele faz:
1. Cria as 13 tabelas a partir de app/models.py (as que já existem não são
   alteradas nem apagadas, então pode rodar mais de uma vez sem perder dados).
2. Grava o catálogo fixo de 16 permissões (RN45).
3. Cria os 3 perfis padrão e liga as permissões de cada um.
4. Cadastra os fornecedores atuais (EcoFlex, Brucke e Ymax).
5. Se ainda não existir, cria o usuário Desenvolvedor (RN42), pedindo
   nome, e-mail e senha no terminal. Nenhuma senha fica escrita no código.

Tudo dos passos 2 a 5 roda em uma única transação: se algo falhar, nada é gravado.
"""
import getpass
import re

from app.database import Base, engine, transacao
from app.models import Fornecedor, Perfil, Permissao, Usuario
from app.security import gerar_hash_senha

# Catálogo fixo de permissões (RN45): (código, descrição, área)
PERMISSOES = [
    ("ver_envios", "Ver envios de amanhã", "Envios"),
    ("ver_previsoes", "Ver previsões dos próximos dias", "Envios"),
    ("alterar_status_venda", "Alterar status de venda", "Envios"),
    ("sincronizar_vendas", "Sincronizar e importar vendas", "Vendas"),
    ("cadastrar_venda_manual", "Cadastrar venda manual", "Vendas"),
    ("ver_estoque", "Ver estoque", "Estoque"),
    ("registrar_devolucao", "Registrar devolução", "Estoque"),
    ("alterar_condicao_peca", "Alterar condição e liberar peça bloqueada", "Estoque"),
    ("registrar_venda_balcao", "Registrar venda de balcão", "Balcão"),
    ("cancelar_venda_balcao", "Cancelar venda de balcão", "Balcão"),
    ("ver_custos", "Ver custos e valor do estoque", "Financeiro"),
    ("gerenciar_produtos", "Gerenciar produtos", "Cadastros"),
    ("gerenciar_fornecedores", "Gerenciar fornecedores", "Cadastros"),
    ("gerenciar_contas_ml", "Gerenciar contas do Mercado Livre", "Administração"),
    ("gerenciar_usuarios", "Gerenciar usuários", "Administração"),
    ("gerenciar_perfis", "Gerenciar perfis", "Administração"),
]

TODAS = [codigo for codigo, _, _ in PERMISSOES]

# Perfis padrão: (nome, nível, tela inicial, permissões)
PERFIS = [
    ("Desenvolvedor", 1, "envios", TODAS),       # RN42: todas, fixas
    ("Administrador", 2, "envios", TODAS),       # começa com todas
    ("Vendedor", 3, "estoque", ["ver_estoque", "registrar_venda_balcao"]),
]

FORNECEDORES = ["EcoFlex", "Brucke", "Ymax"]


def senha_valida(senha: str) -> bool:
    """RN48: mínimo 5 caracteres e pelo menos 1 caractere especial."""
    return len(senha) >= 5 and re.search(r"[^A-Za-z0-9]", senha) is not None


def criar_tabelas():
    Base.metadata.create_all(engine)
    print(f"Tabelas conferidas/criadas: {len(Base.metadata.tables)}")


def gravar_dados_iniciais(sessao):
    # 1. Catálogo de permissões
    por_codigo = {p.codigo: p for p in sessao.query(Permissao).all()}
    for codigo, descricao, area in PERMISSOES:
        if codigo not in por_codigo:
            nova = Permissao(codigo=codigo, descricao=descricao, area=area)
            sessao.add(nova)
            por_codigo[codigo] = nova
    print(f"Permissões no catálogo: {len(PERMISSOES)}")

    # 2. Perfis padrão (só cria se ainda não existe, para não desfazer
    #    personalizações feitas depois pela tela de Administração)
    for nome, nivel, tela, codigos in PERFIS:
        if sessao.query(Perfil).filter_by(nome=nome).first() is None:
            perfil = Perfil(nome=nome, nivel=nivel, tela_inicial=tela, ativo=True)
            perfil.permissoes = [por_codigo[c] for c in codigos]
            sessao.add(perfil)
            print(f"Perfil criado: {nome} ({len(codigos)} permissões)")

    # 3. Fornecedores atuais
    for nome in FORNECEDORES:
        if sessao.query(Fornecedor).filter_by(nome=nome).first() is None:
            sessao.add(Fornecedor(nome=nome, ativo=True))
            print(f"Fornecedor criado: {nome}")

    sessao.flush()  # manda os INSERTs para o banco, para achar o perfil abaixo

    # 4. Usuário Desenvolvedor (único, RN42)
    dev = sessao.query(Perfil).filter_by(nome="Desenvolvedor").one()
    if sessao.query(Usuario).filter_by(perfil_id=dev.id).first() is None:
        print("\nCriando o usuário Desenvolvedor:")
        nome = input("Nome: ").strip()
        email = input("E-mail: ").strip().lower()
        senha = getpass.getpass("Senha (mín. 5 caracteres e 1 especial): ")
        if not nome or "@" not in email or not senha_valida(senha):
            raise ValueError("Dados inválidos para o Desenvolvedor. Nada foi gravado.")
        sessao.add(Usuario(nome=nome, email=email, senha_hash=gerar_hash_senha(senha),
                           perfil_id=dev.id, ativo=True))
        print(f"Usuário Desenvolvedor criado: {email}")


if __name__ == "__main__":
    criar_tabelas()
    with transacao() as sessao:
        gravar_dados_iniciais(sessao)
    print("\nBanco pronto.")
