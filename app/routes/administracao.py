"""
Rotas da T07 Administração: abas Usuários (RF17), Perfis (RF18) e Contas do ML.
Na aba Contas do ML, por enquanto, só se cadastra a conta (apelido e número);
o botão de conectar pela API (tokens) entra com o RF06.

Mesmo padrão da T06 (app/routes/cadastros.py), com um caso a mais:
AcessoNegado (regra de nível, RN43/RN44) → 403 + log de segurança.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.dependencias import (exigir_permissao, ip_do_cliente, negar_acesso, nivel_abaixo,
                              tem_permissao, usuario_logado)
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import Usuario
from app.services import conta_ml_service, perfil_service, usuario_service
from app.services.erros import AcessoNegado, ErroNegocio, RegistroNaoEncontrado
from app.telas import TELAS
from app.validations.administracao import NIVEIS_CRIAVEIS
from app.validations.cadastros import converter_id

router = APIRouter(prefix="/administracao")

pode_usuarios = exigir_permissao("gerenciar_usuarios")
pode_perfis = exigir_permissao("gerenciar_perfis")
pode_contas = exigir_permissao("gerenciar_contas_ml")


def voltar(url):
    return RedirectResponse(url, status_code=303)


@router.get("")
def administracao(usuario: Usuario = Depends(usuario_logado)):
    """/administracao abre a primeira aba que o perfil pode usar."""
    if tem_permissao(usuario, "gerenciar_usuarios"):
        return voltar("/administracao/usuarios")
    if tem_permissao(usuario, "gerenciar_perfis"):
        return voltar("/administracao/perfis")
    return voltar("/administracao/contas-ml")  # sem permissão, essa rota responde 403


# ===========================================================================
# ABA USUÁRIOS (RF17)
# ===========================================================================
def pagina_usuarios(request, ator, form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "administracao/usuarios.html",
        {
            "titulo": "Administração · Usuários",
            "usuario": ator,
            "usuarios": usuario_service.listar_usuarios(),
            # Autocadastro: cadastros aguardando aprovação (cartão próprio)
            "pendentes": usuario_service.listar_pendentes(),
            "perfis": perfil_service.perfis_atribuiveis(ator),
            "form": form or {},
            "erros": erros or {},
            "erro_geral": erro_geral,
        },
        status_code=status_code,
    )


@router.get("/usuarios")
def lista_usuarios(request: Request, editar: int = None, ator: Usuario = Depends(pode_usuarios)):
    form = {}
    if editar:
        try:
            alvo = usuario_service.obter_usuario(editar)
        except RegistroNaoEncontrado as erro:
            raise HTTPException(status_code=404, detail=erro.mensagem)
        if alvo.perfil is None:
            # Autocadastro: sem perfil não há o que editar; o perfil vem do "Aprovar"
            adicionar_mensagem(request, "Este usuário não tem perfil. Use \"Aprovar\" em "
                                        "\"Cadastros pendentes\".", "aviso")
            return voltar("/administracao/usuarios")
        if not nivel_abaixo(ator, alvo.perfil.nivel):
            negar_acesso(request, ator, f"editar usuário {alvo.id} (nível)", usuario_service.MSG_NIVEL)
        form = {"id": alvo.id, "nome": alvo.nome, "email": alvo.email, "perfil_id": alvo.perfil_id}
    return pagina_usuarios(request, ator, form)


@router.post("/usuarios/salvar")
async def salvar_usuario(request: Request, ator: Usuario = Depends(pode_usuarios)):
    form = dict(await request.form())
    usuario_id = converter_id(form.get("id"))
    try:
        alvo = usuario_service.salvar_usuario(form, ator, ip_do_cliente(request), usuario_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"salvar usuário {usuario_id} (nível)", erro.mensagem)
    except ErroNegocio as erro:
        form.pop("senha", None)  # a senha digitada nunca volta para a página
        return pagina_usuarios(request, ator, form, erro.erros, erro.mensagem, 400)

    adicionar_mensagem(request, f"Usuário {alvo.nome} salvo.")
    return voltar("/administracao/usuarios")


@router.post("/usuarios/{usuario_id}/inativar")
def inativar_usuario(usuario_id: int, request: Request, ator: Usuario = Depends(pode_usuarios)):
    return mudar_situacao_usuario(request, usuario_id, False, ator)


@router.post("/usuarios/{usuario_id}/reativar")
def reativar_usuario(usuario_id: int, request: Request, ator: Usuario = Depends(pode_usuarios)):
    return mudar_situacao_usuario(request, usuario_id, True, ator)


def mudar_situacao_usuario(request, usuario_id, ativo, ator):
    try:
        alvo = usuario_service.alterar_situacao_usuario(usuario_id, ativo, ator, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"alterar situação do usuário {usuario_id} (nível)", erro.mensagem)
    situacao = "reativado" if ativo else "inativado"
    if ativo and alvo.perfil_id is None:
        situacao = "reativado e de volta aos cadastros pendentes"
    adicionar_mensagem(request, f"Usuário {alvo.nome} {situacao}.")
    return voltar("/administracao/usuarios")


# ---------------------------------------------------------------------------
# Cadastros pendentes (autocadastro). Mesma permissão da aba: sem
# "gerenciar usuários" → 403 + log de segurança (RN24, pelo pode_usuarios).
# ---------------------------------------------------------------------------
@router.post("/usuarios/{usuario_id}/aprovar")
async def aprovar_cadastro(usuario_id: int, request: Request, ator: Usuario = Depends(pode_usuarios)):
    form = await request.form()
    try:
        alvo, perfil = usuario_service.aprovar_cadastro(
            usuario_id, form.get("perfil_id"), ator, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"aprovar cadastro {usuario_id} (nível)", erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Cadastro de {alvo.nome} aprovado com o perfil {perfil.nome}.")
    return voltar("/administracao/usuarios")


@router.post("/usuarios/{usuario_id}/recusar")
def recusar_cadastro(usuario_id: int, request: Request, ator: Usuario = Depends(pode_usuarios)):
    try:
        alvo = usuario_service.recusar_cadastro(usuario_id, ator, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"recusar cadastro {usuario_id} (nível)", erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Cadastro de {alvo.nome} recusado. Ele não consegue entrar.")
    return voltar("/administracao/usuarios")


# ===========================================================================
# ABA PERFIS (RF18)
# ===========================================================================
def pagina_perfis(request, ator, form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "administracao/perfis.html",
        {
            "titulo": "Administração · Perfis",
            "usuario": ator,
            "perfis": perfil_service.listar_perfis(),
            "catalogo": perfil_service.catalogo_por_area(),
            # RN43: o formulário só oferece níveis abaixo do de quem está logado
            "niveis": [n for n in NIVEIS_CRIAVEIS if nivel_abaixo(ator, n)],
            "telas": TELAS,
            "form": form or {"permissoes": []},
            "erros": erros or {},
            "erro_geral": erro_geral,
        },
        status_code=status_code,
    )


@router.get("/perfis")
def lista_perfis(request: Request, editar: int = None, ator: Usuario = Depends(pode_perfis)):
    form = {"permissoes": []}
    if editar:
        try:
            perfil = perfil_service.obter_perfil(editar)
            perfil_service.conferir_pode_gerenciar(ator, perfil)
        except RegistroNaoEncontrado as erro:
            raise HTTPException(status_code=404, detail=erro.mensagem)
        except AcessoNegado as erro:
            negar_acesso(request, ator, f"editar perfil {editar} (nível)", erro.mensagem)
        form = {
            "id": perfil.id, "nome": perfil.nome, "nivel": perfil.nivel,
            "tela_inicial": perfil.tela_inicial,
            "permissoes": [p.codigo for p in perfil.permissoes],
        }
    return pagina_perfis(request, ator, form)


@router.post("/perfis/salvar")
async def salvar_perfil(request: Request, ator: Usuario = Depends(pode_perfis)):
    dados_form = await request.form()
    marcadas = dados_form.getlist("permissoes")  # várias caixas com o mesmo nome
    form = dict(dados_form)
    form["permissoes"] = marcadas
    perfil_id = converter_id(form.get("id"))
    try:
        perfil = perfil_service.salvar_perfil(form, marcadas, ator, ip_do_cliente(request), perfil_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"salvar perfil {perfil_id} (nível)", erro.mensagem)
    except ErroNegocio as erro:
        return pagina_perfis(request, ator, form, erro.erros, erro.mensagem, 400)

    adicionar_mensagem(request, f"Perfil {perfil.nome} salvo.")
    return voltar("/administracao/perfis")


@router.post("/perfis/{perfil_id}/inativar")
def inativar_perfil(perfil_id: int, request: Request, ator: Usuario = Depends(pode_perfis)):
    return mudar_situacao_perfil(request, perfil_id, False, ator)


@router.post("/perfis/{perfil_id}/reativar")
def reativar_perfil(perfil_id: int, request: Request, ator: Usuario = Depends(pode_perfis)):
    return mudar_situacao_perfil(request, perfil_id, True, ator)


def mudar_situacao_perfil(request, perfil_id, ativo, ator):
    try:
        perfil = perfil_service.alterar_situacao_perfil(perfil_id, ativo, ator, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except AcessoNegado as erro:
        negar_acesso(request, ator, f"alterar situação do perfil {perfil_id} (nível)", erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")  # RN46
    else:
        situacao = "reativado" if ativo else "inativado"
        adicionar_mensagem(request, f"Perfil {perfil.nome} {situacao}.")
    return voltar("/administracao/perfis")


# ===========================================================================
# ABA CONTAS DO ML (RN31, RN33)
# ===========================================================================
def pagina_contas(request, ator, form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "administracao/contas_ml.html",
        {
            "titulo": "Administração · Contas do ML",
            "usuario": ator,
            "contas": conta_ml_service.listar_contas(),
            "form": form or {},
            "erros": erros or {},
            "erro_geral": erro_geral,
        },
        status_code=status_code,
    )


@router.get("/contas-ml")
def lista_contas(request: Request, editar: int = None, ator: Usuario = Depends(pode_contas)):
    form = {}
    if editar:
        try:
            conta = conta_ml_service.obter_conta(editar)
        except RegistroNaoEncontrado as erro:
            raise HTTPException(status_code=404, detail=erro.mensagem)
        # RN41: só apelido e número vão para o formulário; o token nunca vai para a tela
        form = {"id": conta.id, "apelido": conta.apelido, "seller_id": conta.seller_id,
                "conectada": bool(conta.access_token)}
    return pagina_contas(request, ator, form)


@router.post("/contas-ml/salvar")
async def salvar_conta(request: Request, ator: Usuario = Depends(pode_contas)):
    form = dict(await request.form())
    conta_id = converter_id(form.get("id"))
    try:
        conta = conta_ml_service.salvar_conta(form, ator, ip_do_cliente(request), conta_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        if conta_id:  # mantém o número travado se a conta já estiver conectada
            form["conectada"] = bool(conta_ml_service.obter_conta(conta_id).access_token)
        return pagina_contas(request, ator, form, erro.erros, erro.mensagem, 400)

    adicionar_mensagem(request, f"Conta {conta.apelido} salva.")
    return voltar("/administracao/contas-ml")


@router.post("/contas-ml/{conta_id}/inativar")
def inativar_conta(conta_id: int, request: Request, ator: Usuario = Depends(pode_contas)):
    return mudar_situacao_conta(request, conta_id, False, ator)


@router.post("/contas-ml/{conta_id}/reativar")
def reativar_conta(conta_id: int, request: Request, ator: Usuario = Depends(pode_contas)):
    return mudar_situacao_conta(request, conta_id, True, ator)


def mudar_situacao_conta(request, conta_id, ativa, ator):
    try:
        conta = conta_ml_service.alterar_situacao_conta(conta_id, ativa, ator, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    situacao = "reativada" if ativa else "inativada"
    adicionar_mensagem(request, f"Conta {conta.apelido} {situacao}.")
    return voltar("/administracao/contas-ml")
