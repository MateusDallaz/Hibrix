"""
"Porteiros" das rotas: quem está logado e o que pode fazer (RN24, RN29, RN42).

No FastAPI, uma dependência é uma função que roda ANTES da rota. Se ela
lança um erro, a rota nem chega a executar. Uso:

    @router.get("/estoque")
    def estoque(usuario=Depends(exigir_permissao("ver_estoque"))):
        ...  # só chega aqui quem está logado e tem a permissão

Como funciona a sessão: depois do login guardamos só o id do usuário no
cookie de sessão. O cookie é assinado com a SECRET_KEY, então o usuário não
consegue trocar o id por outro. A cada requisição buscamos o usuário no banco
de novo; assim, se ele for inativado ou o perfil perder uma permissão, isso
vale na hora, sem esperar ele sair e entrar.
"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.models import Perfil, Usuario
from app.services.log_service import registrar_log

MSG_SEM_PERMISSAO = "Acesso não permitido para o seu perfil"  # RN24


def ip_do_cliente(request: Request) -> str:
    """IP de quem fez a requisição, para o log."""
    return request.client.host if request.client else ""


def usuario_logado(request: Request) -> Usuario:
    """Devolve o usuário da sessão. Sem sessão válida → 401 (vai para o login)."""
    usuario_id = request.session.get("usuario_id")
    if not usuario_id:
        raise HTTPException(status_code=401)

    with transacao() as sessao:
        usuario = (
            sessao.query(Usuario)
            # traz perfil e permissões na mesma consulta, para poder usá-los
            # depois que a sessão do banco já foi fechada
            .options(joinedload(Usuario.perfil).joinedload(Perfil.permissoes))
            .filter(Usuario.id == usuario_id)
            .first()
        )

    # RN29: usuário (ou perfil) inativado depois do login perde o acesso.
    # Sem perfil (autocadastro aguardando aprovação) também não entra: o login
    # já barra, e esta é a segunda barreira, para nenhuma rota receber um
    # usuário sem perfil (tem_permissao e nivel_abaixo usam usuario.perfil).
    if (usuario is None or not usuario.ativo
            or usuario.perfil is None or not usuario.perfil.ativo):
        request.session.clear()
        raise HTTPException(status_code=401)
    return usuario


def tem_permissao(usuario: Usuario, codigo: str) -> bool:
    """Confere se o perfil do usuário tem a permissão (ex.: "ver_custos")."""
    if usuario.perfil.nivel == 1:
        return True  # RN42: Desenvolvedor tem todas as permissões, fixas
    return any(p.codigo == codigo for p in usuario.perfil.permissoes)


def nivel_abaixo(usuario: Usuario, nivel_alvo: int) -> bool:
    """
    RN43: o usuário só gerencia usuários e perfis de nível ABAIXO do seu.
    "Abaixo" na hierarquia é número MAIOR: 1 Desenvolvedor > 2 Administrador > 3.
    Exemplo: Administrador (2) gerencia nível 3, mas não outro Administrador (2).
    Isso também protege o Desenvolvedor (nível 1): ninguém está acima dele (RN42).
    """
    return nivel_alvo > usuario.perfil.nivel


def negar_acesso(request: Request, usuario: Usuario, motivo: str, mensagem: str = None):
    """
    Registra a tentativa no log de segurança e responde 403. O log é gravado
    numa transação própria, porque a ação foi recusada e não há nada a gravar
    junto (RN53: tentativas que falham são registradas à parte).
    """
    with transacao() as sessao:
        registrar_log(sessao, "seguranca", "acesso_negado", nivel="aviso",
                      usuario_id=usuario.id, email_tentado=usuario.email,
                      detalhes=f"{motivo} na rota {request.url.path}",
                      ip=ip_do_cliente(request))
    raise HTTPException(status_code=403, detail=mensagem or MSG_SEM_PERMISSAO)


def exigir_permissao(codigo: str):
    """
    Cria a dependência que protege uma rota (RN24). Sem a permissão:
    registra no log de segurança e responde 403 com a mensagem padrão.
    """
    def verificar(request: Request, usuario: Usuario = Depends(usuario_logado)) -> Usuario:
        if not tem_permissao(usuario, codigo):
            negar_acesso(request, usuario, f"permissão {codigo}")
        return usuario

    return verificar


def exigir_alguma_permissao(*codigos: str):
    """
    Para telas que reúnem várias ações (ex.: T03 Vendas): basta ter UMA das
    permissões para abrir a tela. Cada ação dentro dela continua protegida
    pela sua própria permissão.
    """
    def verificar(request: Request, usuario: Usuario = Depends(usuario_logado)) -> Usuario:
        if not any(tem_permissao(usuario, codigo) for codigo in codigos):
            negar_acesso(request, usuario, "permissões " + ", ".join(codigos))
        return usuario

    return verificar
