"""
Validações da T07 Administração: usuários, perfis e contas do ML (seção 10 do planejamento).

Mesmo padrão de validations/cadastros.py: devolve (dados, erros).
Aqui só o que dá para conferir olhando o dado. As regras de nível (RN43),
nome repetido e permissões (RN44) ficam nos services, porque dependem do
banco e de quem está fazendo a ação.
"""
from app.telas import TELAS
from app.validations.cadastros import converter_id, limpar_texto
from app.validations.usuario import email_valido, normalizar_email, senha_valida
from app.validations.vendas import converter_numero_ml

NIVEIS_CRIAVEIS = (2, 3)  # o nível 1 é só do Desenvolvedor, criado pelo script (RN42)
TAMANHO_MAX_SENHA = 128


def validar_nome_email_senha(nome, email, senha, senha_obrigatoria):
    """
    Parte comum do cadastro pela Administração (validar_usuario) e do
    autocadastro (validar_autocadastro): as duas telas seguem a mesma regra.
    senha_obrigatoria: True no cadastro. Na edição, senha vazia = manter a atual.
    A senha não passa por limpar_texto: espaço pode fazer parte dela.
    """
    erros = {}
    nome = limpar_texto(nome)
    email = normalizar_email(email)
    senha = senha or ""

    if not nome:
        erros["nome"] = "Informe o nome."
    elif len(nome) > 100:
        erros["nome"] = "O nome pode ter no máximo 100 caracteres."

    if not email:
        erros["email"] = "Informe o e-mail."
    elif not email_valido(email):
        erros["email"] = "E-mail inválido."

    if senha or senha_obrigatoria:
        if not senha_valida(senha):  # RN48
            erros["senha"] = "A senha deve ter no mínimo 5 caracteres e pelo menos 1 caractere especial."
        elif len(senha) > TAMANHO_MAX_SENHA:
            erros["senha"] = f"A senha pode ter no máximo {TAMANHO_MAX_SENHA} caracteres."

    return {"nome": nome, "email": email, "senha": senha}, erros


def validar_usuario(nome, email, senha, perfil_id, senha_obrigatoria):
    """Cadastro e edição pela Administração (RF17): os campos comuns + o perfil."""
    dados, erros = validar_nome_email_senha(nome, email, senha, senha_obrigatoria)

    dados["perfil_id"] = converter_id(perfil_id)
    if dados["perfil_id"] is None:
        erros["perfil_id"] = "Escolha o perfil."

    return dados, erros


def validar_autocadastro(nome, email, senha, confirmacao):
    """
    Autocadastro (tela pública /cadastro): os campos comuns + a confirmação
    da senha. Não tem perfil: quem escolhe é o administrador, na aprovação.
    """
    dados, erros = validar_nome_email_senha(nome, email, senha, senha_obrigatoria=True)
    # Só confere a confirmação se a senha já passou na RN48 (uma mensagem por vez)
    if "senha" not in erros and (confirmacao or "") != dados["senha"]:
        erros["confirmacao"] = "A confirmação não é igual à senha."
    return dados, erros


def validar_perfil(nome, nivel, tela_inicial):
    erros = {}
    nome = limpar_texto(nome)
    nivel = converter_id(nivel)
    tela_inicial = limpar_texto(tela_inicial)

    if not nome:
        erros["nome"] = "Informe o nome do perfil."
    elif len(nome) > 50:
        erros["nome"] = "O nome pode ter no máximo 50 caracteres."

    if nivel not in NIVEIS_CRIAVEIS:
        erros["nivel"] = "Escolha um nível válido."

    if tela_inicial not in TELAS:
        erros["tela_inicial"] = "Escolha a tela inicial."

    return {"nome": nome, "nivel": nivel, "tela_inicial": tela_inicial}, erros


def validar_conta_ml(apelido, seller_id):
    """
    Conta do Mercado Livre (aba Contas do ML).
    - apelido: nome curto para reconhecer a conta na tela ("CS Peças", "Conta 2").
    - seller_id: número da conta no ML. Só dígitos, igual ao número do pedido.
      Quando a conta for conectada (RF06), o ML devolve esse número junto com
      o token, e o sistema confere se é a mesma conta (RN33).
    """
    erros = {}
    apelido = limpar_texto(apelido)
    if not apelido:
        erros["apelido"] = "Informe o apelido da conta."
    elif len(apelido) > 50:
        erros["apelido"] = "O apelido pode ter no máximo 50 caracteres."

    seller_id, erro = converter_numero_ml(seller_id, True, "número da conta")
    if erro:
        erros["seller_id"] = erro

    return {"apelido": apelido, "seller_id": seller_id}, erros
