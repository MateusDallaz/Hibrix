"""
Rotas da T06 Cadastros: abas Produtos e Fornecedores (RF02, RF03).

Padrão de todas as rotas que gravam (POST):
1. exigir_permissao() barra quem não pode (RN24);
2. o service valida e grava (com log na mesma transação);
3. deu certo → mensagem + redirecionamento (303) para a lista;
4. ErroNegocio → mostra a página de novo com os erros e o que foi digitado.

As rotas não têm regra de negócio: elas só recebem o formulário, chamam o
service e escolhem a resposta. As regras ficam em app/services/.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.dependencias import exigir_permissao, ip_do_cliente, tem_permissao, usuario_logado
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import MODELOS_PRODUTO, Usuario
from app.services import estoque_service, fornecedor_service, produto_service
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.validations.cadastros import converter_id, sugere_sob_encomenda

router = APIRouter(prefix="/cadastros")

ver_produtos = exigir_permissao("gerenciar_produtos")
ver_fornecedores = exigir_permissao("gerenciar_fornecedores")


def voltar(url):
    """Redirecionamento 303: o navegador abre a lista com GET (F5 não reenvia o formulário)."""
    return RedirectResponse(url, status_code=303)


@router.get("")
def cadastros(usuario: Usuario = Depends(usuario_logado)):
    """/cadastros abre a primeira aba que o perfil pode usar."""
    if tem_permissao(usuario, "gerenciar_produtos"):
        return voltar("/cadastros/produtos")
    return voltar("/cadastros/fornecedores")  # sem nenhuma das duas, essa rota dá 403


# ===========================================================================
# ABA FORNECEDORES (RF02)
# ===========================================================================
def pagina_fornecedores(request, usuario, form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "cadastros/fornecedores.html",
        {
            "titulo": "Cadastros · Fornecedores",
            "usuario": usuario,
            "fornecedores": fornecedor_service.listar_fornecedores(),
            "form": form or {},
            "erros": erros or {},
            "erro_geral": erro_geral,
        },
        status_code=status_code,
    )


@router.get("/fornecedores")
def lista_fornecedores(request: Request, editar: int = None,
                       usuario: Usuario = Depends(ver_fornecedores)):
    form = {}
    if editar:  # ?editar=3 abre o formulário preenchido com o fornecedor 3
        try:
            fornecedor = fornecedor_service.obter_fornecedor(editar)
        except RegistroNaoEncontrado as erro:
            raise HTTPException(status_code=404, detail=erro.mensagem)
        form = {"id": fornecedor.id, "nome": fornecedor.nome, "contato": fornecedor.contato or ""}
    return pagina_fornecedores(request, usuario, form)


@router.post("/fornecedores/salvar")
async def salvar_fornecedor(request: Request, usuario: Usuario = Depends(ver_fornecedores)):
    form = dict(await request.form())
    fornecedor_id = converter_id(form.get("id"))
    try:
        fornecedor = fornecedor_service.salvar_fornecedor(
            form.get("nome"), form.get("contato"), usuario, ip_do_cliente(request), fornecedor_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        return pagina_fornecedores(request, usuario, form, erro.erros, erro.mensagem, 400)

    adicionar_mensagem(request, f"Fornecedor {fornecedor.nome} salvo.")
    return voltar("/cadastros/fornecedores")


@router.post("/fornecedores/{fornecedor_id}/inativar")
def inativar_fornecedor(fornecedor_id: int, request: Request,
                        usuario: Usuario = Depends(ver_fornecedores)):
    return mudar_situacao_fornecedor(request, fornecedor_id, False, usuario)


@router.post("/fornecedores/{fornecedor_id}/reativar")
def reativar_fornecedor(fornecedor_id: int, request: Request,
                        usuario: Usuario = Depends(ver_fornecedores)):
    return mudar_situacao_fornecedor(request, fornecedor_id, True, usuario)


def mudar_situacao_fornecedor(request, fornecedor_id, ativo, usuario):
    try:
        fornecedor = fornecedor_service.alterar_situacao_fornecedor(
            fornecedor_id, ativo, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    situacao = "reativado" if ativo else "inativado"
    adicionar_mensagem(request, f"Fornecedor {fornecedor.nome} {situacao}.")
    return voltar("/cadastros/fornecedores")


@router.post("/fornecedores/{fornecedor_id}/excluir")
def excluir_fornecedor(fornecedor_id: int, request: Request,
                       usuario: Usuario = Depends(ver_fornecedores)):
    try:
        nome = fornecedor_service.excluir_fornecedor(fornecedor_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Fornecedor {nome} excluído.")
    return voltar("/cadastros/fornecedores")


# ===========================================================================
# ABA PRODUTOS (RF03)
# ===========================================================================
def filtros_da_url(request):
    """Lê os filtros da lista (?busca=...&fornecedor=...&situacao=...)."""
    situacao = request.query_params.get("situacao", "ativos")
    if situacao not in ("ativos", "inativos", "todos"):
        situacao = "ativos"
    return {
        "busca": request.query_params.get("busca", ""),
        "fornecedor": converter_id(request.query_params.get("fornecedor")),
        "situacao": situacao,
    }


def pagina_produtos(request, usuario, form=None, erros=None, erro_geral=None, status_code=200,
                    form_entrada=None, erros_entrada=None, confirmar_entrada=None):
    filtros = filtros_da_url(request)
    # Botão "Entrada" da lista: /cadastros/produtos?entrada=ID já escolhe o produto
    if form_entrada is None:
        form_entrada = {"produto_id": converter_id(request.query_params.get("entrada")), "quantidade": "1"}
    return templates.TemplateResponse(
        request, "cadastros/produtos.html",
        {
            "titulo": "Cadastros · Produtos",
            "usuario": usuario,
            "produtos": produto_service.listar_produtos(
                filtros["busca"], filtros["fornecedor"], filtros["situacao"]),
            # Coluna "Em estoque": peças Disponíveis de cada produto, contadas na hora
            "em_estoque": produto_service.pecas_disponiveis_por_produto(),
            "fornecedores": fornecedor_service.listar_fornecedores(),
            "modelos": MODELOS_PRODUTO,
            "filtros": filtros,
            "form": form or {},
            "erros": erros or {},
            "erro_geral": erro_geral,
            # Entrada de peças (RF04): só produtos ativos podem receber peças
            "produtos_ativos": produto_service.listar_produtos(situacao="ativos"),
            "form_entrada": form_entrada,
            "erros_entrada": erros_entrada or {},
            # Texto da pergunta quando o produto já tem peças Disponíveis (None = sem pergunta)
            "confirmar_entrada": confirmar_entrada,
        },
        status_code=status_code,
    )


@router.get("/produtos")
def lista_produtos(request: Request, editar: int = None,
                   usuario: Usuario = Depends(ver_produtos)):
    form = {}
    if editar:
        try:
            produto = produto_service.obter_produto(editar)
        except RegistroNaoEncontrado as erro:
            raise HTTPException(status_code=404, detail=erro.mensagem)
        form = {
            "id": produto.id,
            "codigo_interno": produto.codigo_interno,
            "codigo_fabricante": produto.codigo_fabricante,
            "nome": produto.nome,
            "fornecedor_id": produto.fornecedor_id,
            "modelo": produto.modelo or "",
            "custo_padrao": produto.custo_padrao,
            "sob_encomenda": produto.sob_encomenda,
        }
    return pagina_produtos(request, usuario, form)


@router.post("/produtos/salvar")
async def salvar_produto(request: Request, usuario: Usuario = Depends(ver_produtos)):
    form = dict(await request.form())
    produto_id = converter_id(form.get("id"))
    try:
        produto = produto_service.salvar_produto(form, usuario, ip_do_cliente(request), produto_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        return pagina_produtos(request, usuario, form, erro.erros, erro.mensagem, 400)

    adicionar_mensagem(request, f"Produto {produto.codigo_interno} salvo.")
    # RN39: só um aviso; o produto já foi salvo como o usuário escolheu
    if not produto.sob_encomenda and sugere_sob_encomenda(
            produto.codigo_interno, produto.codigo_fabricante):
        adicionar_mensagem(
            request, "O código termina em X. Confira se este produto é sob encomenda.", "aviso")
    return voltar("/cadastros/produtos")


@router.post("/produtos/{produto_id}/inativar")
def inativar_produto(produto_id: int, request: Request, usuario: Usuario = Depends(ver_produtos)):
    return mudar_situacao_produto(request, produto_id, False, usuario)


@router.post("/produtos/{produto_id}/reativar")
def reativar_produto(produto_id: int, request: Request, usuario: Usuario = Depends(ver_produtos)):
    return mudar_situacao_produto(request, produto_id, True, usuario)


def mudar_situacao_produto(request, produto_id, ativo, usuario):
    try:
        produto = produto_service.alterar_situacao_produto(
            produto_id, ativo, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        situacao = "reativado" if ativo else "inativado"
        adicionar_mensagem(request, f"Produto {produto.codigo_interno} {situacao}.")
    return voltar("/cadastros/produtos")


@router.post("/produtos/{produto_id}/excluir")
def excluir_produto(produto_id: int, request: Request, usuario: Usuario = Depends(ver_produtos)):
    try:
        codigo = produto_service.excluir_produto(produto_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Produto {codigo} excluído.")
    return voltar("/cadastros/produtos")


# ===========================================================================
# ENTRADA MANUAL DE PEÇAS (RF04: carga inicial do estoque e compras)
# ===========================================================================
@router.post("/produtos/entrada")
async def entrada_de_pecas(request: Request, usuario: Usuario = Depends(ver_produtos)):
    form = dict(await request.form())
    try:
        # RN27: só quem vê custos pode informar o custo; os outros usam o custo padrão
        produto, ids = estoque_service.dar_entrada(
            form, tem_permissao(usuario, "ver_custos"), usuario, ip_do_cliente(request))
    except ErroNegocio as erro:
        if "confirmar" in erro.erros:
            # Não é erro: o produto já tem peças Disponíveis e a entrada precisa
            # ser confirmada. A tela mostra a pergunta e o botão "Confirmar entrada".
            return pagina_produtos(request, usuario, form_entrada=form, confirmar_entrada=erro.mensagem)
        return pagina_produtos(request, usuario, erro_geral=erro.mensagem, status_code=400,
                               form_entrada=form, erros_entrada=erro.erros)

    faixa =f"{ids[0]}" if len(ids) == 1 else f"{ids[0]} a {ids[-1]}"
    adicionar_mensagem(request, f"Entrada registrada: {len(ids)} peça(s) de {produto.codigo_interno} "
                                f"· {produto.nome} (peças {faixa}), todas Disponíveis.")
    return voltar(f"/cadastros/produtos?entrada={produto.id}#entrada")
