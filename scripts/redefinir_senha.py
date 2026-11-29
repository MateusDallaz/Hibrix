"""
Redefine a senha de um usuário pelo terminal.

Por que pelo terminal?
O usuário Desenvolvedor (nível 1) é o topo da hierarquia: pela tela ninguém
pode alterar a senha dele (RN42, RN44). Se a senha for perdida ou criada
errada, este script é a forma de recuperar o acesso. Só quem tem acesso SSH
ao servidor (ou ao .env local) consegue rodar.

Como rodar (na pasta raiz do projeto, com o .env preenchido):

    python -m scripts.redefinir_senha

O que ele faz:
1. Pede o e-mail do usuário e a senha nova (a senha não aparece na tela).
2. Valida a senha (RN48: mínimo 5 caracteres e 1 especial).
3. Grava o novo hash PBKDF2 SHA-512 (RN40) e um log de segurança
   na mesma transação (RN22, RN53). O log nunca guarda a senha (RN52).
"""
import getpass

from app.database import transacao
from app.models import Usuario
from app.security import gerar_hash_senha
from app.services.log_service import registrar_log
from scripts.criar_banco import senha_valida


def redefinir():
    email = input("E-mail do usuário: ").strip().lower()

    with transacao() as sessao:
        usuario = sessao.query(Usuario).filter_by(email=email).first()
        if usuario is None:
            raise ValueError("Nenhum usuário com esse e-mail. Nada foi alterado.")

        perfil = usuario.perfil.nome if usuario.perfil else "sem perfil (autocadastro)"
        print(f"Usuário encontrado: {usuario.nome} (perfil: {perfil})")
        senha = getpass.getpass("Senha nova (mín. 5 caracteres e 1 especial): ")
        confirmacao = getpass.getpass("Repita a senha nova: ")

        if senha != confirmacao:
            raise ValueError("As senhas não conferem. Nada foi alterado.")
        if not senha_valida(senha):
            raise ValueError("Senha fora da regra (RN48). Nada foi alterado.")

        usuario.senha_hash = gerar_hash_senha(senha)
        registrar_log(sessao, "seguranca", "senha_redefinida_terminal", nivel="aviso",
                      usuario_id=usuario.id, entidade="usuarios", entidade_id=usuario.id,
                      detalhes="Senha redefinida pelo script scripts/redefinir_senha.py")

    print("Senha alterada com sucesso.")


if __name__ == "__main__":
    redefinir()
