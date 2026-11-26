"""
Validações da T07 Administração: usuários e perfis (seção 10 do planejamento).

Mesmo padrão de validations/cadastros.py: devolve (dados, erros).
Aqui só o que dá para conferir olhando o dado. As regras de nível (RN43),
nome repetido e permissões (RN44) ficam nos services, porque dependem do
banco e de quem está fazendo a ação.
"""
from app.telas import TELAS
from app.validations.cadastros import converter_id, limpar_texto
from app.validations.usuario import email_valido, normalizar_email, senha_valida

NIVEIS_CRIAVEIS = (2, 3)  # o nível 1 é só do Desenvolvedor, criado pelo script (RN42)
TAMANHO_MAX_SENHA = 128


def validar_usuario(nome, email, senha, perfil_id, senha_obrigatoria):
    """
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

    perfil_id = converter_id(perfil_id)
    if perfil_id is None:
        erros["perfil_id"] = "Escolha o perfil."

    return {"nome": nome, "email": email, "senha": senha, "perfil_id": perfil_id}, erros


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
