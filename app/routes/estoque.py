"""
Rotas da T04 Estoque e da T05 Detalhe da peça (RF05, RF12, RF13, RF14).

- GET  /estoque                      → valor por fornecedor + lista de peças
- GET  /estoque/devolucao?pedido=... → busca a venda de origem e mostra o formulário
- POST /estoque/devolucao            → registra a devolução
- GET  /estoque/pecas/{id}           → T05: dados e linha do tempo da peça
- POST /estoque/pecas/{id}/condicao  → muda a condição / libera peça bloqueada
- POST /estoque/pecas/{id}/estornar  → exclui peça lançada por engano na entrada
- POST /estoque/pecas/{id}/balcao    → venda de balcão da peça (RF16)
- POST /estoque/balcao/{id}/cancelar → cancela a venda de balcão (RN28)
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.dependencias import exigir_permissao, ip_do_cliente, tem_permissao
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import STATUS_PECA, Usuario
from app.services import (balcao_service, devolucao_service, estoque_service, fornecedor_service,
                          produto_service)
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.validations.cadastros import converter_id

router = APIRouter(prefix="/estoque")

pode_ver = exigir_permissao("ver_estoque")
pode_devolver = exigir_permissao("registrar_devolucao")
pode_mudar_condicao = exigir_permissao("alterar_condicao_peca")
pode_vender_balcao = exigir_permissao("registrar_venda_balcao")
pode_cancelar_balcao = exigir_permissao("cancelar_venda_balcao")
# Estornar uma entrada exige a mesma permissão de DAR a entrada (Produtos → Entrada)
pode_estornar = exigir_permissao("gerenciar_produtos")


@router.get("")
def estoque(request: Request, usuario: Usuario = Depends(pode_ver)):
    # RN38: sem "ver previsões" a pessoa só vê Disponível/Indisponível, então
    # também não filtra por status nem vê o alerta de bloqueadas
    ve_detalhes = tem_permissao(usuario, "ver_previsoes")
    status = request.query_params.get("status", "em_estoque")
    if not ve_detalhes or status not in (*STATUS_PECA, "em_estoque", "todos"):
        status = "em_estoque"
    filtros = {
        "status": status,
        "fornecedor": converter_id(request.query_params.get("fornecedor")),
        "busca": request.query_params.get("busca", ""),
    }
    return templates.TemplateResponse(
        request, "estoque/estoque.html",
        {
            "titulo": "Estoque",
            "usuario": usuario,
            "ve_detalhes": ve_detalhes,
            # RN27: o resumo de valor só é calculado para quem pode ver custos
            # O filtro "Fornecedor" vale para a tela inteira: lista de peças E valor
            "resumo": (estoque_service.resumo_do_valor(filtros["fornecedor"])
                       if tem_permissao(usuario, "ver_custos") else None),
            "bloqueadas": estoque_service.quantidade_bloqueadas() if ve_detalhes else 0,
            "pecas": estoque_service.listar_pecas(filtros["fornecedor"], filtros["status"], filtros["busca"]),
            # Coluna "Disponíveis do produto": {produto_id: peças Disponíveis}, numa
            # consulta só (GROUP BY), a mesma da coluna "Em estoque" da tela de Produtos.
            # Não envolve custo, então aparece para todos que veem o estoque.
            "disponiveis": produto_service.pecas_disponiveis_por_produto(),
            "fornecedores": fornecedor_service.listar_fornecedores(),
            "lista_status": STATUS_PECA,
            "filtros": filtros,
            # Bloco "Vendas de balcão recentes": para quem vende ou cancela
            "vendas_balcao": (balcao_service.vendas_recentes()
                              if tem_permissao(usuario, "registrar_venda_balcao")
                              or tem_permissao(usuario, "cancelar_venda_balcao") else []),
        },
    )


# ===========================================================================
# DEVOLUÇÃO (RF05, J2)
# ===========================================================================
def pagina_devolucao(request, usuario, pedido="", venda=None, elegiveis=None, ja_devolvidas=0,
                     form=None, erros=None, erro_geral=None, status_code=200):
    return templates.TemplateResponse(
        request, "estoque/devolucao.html",
        {
            "titulo": "Registrar devolução",
            "usuario": usuario,
            "pedido": pedido,
            "venda": venda,
            "elegiveis": elegiveis or [],
            "ja_devolvidas": ja_devolvidas,
            "form": form or {"marcadas": []},
            "erros": erros or {},
            "erro_geral": erro_geral,
        },
        status_code=status_code,
    )


@router.get("/devolucao")
def devolucao(request: Request, pedido: str = "", usuario: Usuario = Depends(pode_devolver)):
    if not pedido:
        return pagina_devolucao(request, usuario)
    try:
        venda, elegiveis, ja_devolvidas = devolucao_service.consultar_venda(pedido)
    except ErroNegocio as erro:  # F2: venda inexistente ou não enviada → recusa explicando
        return pagina_devolucao(request, usuario, pedido, erro_geral=erro.mensagem, status_code=400)
    return pagina_devolucao(request, usuario, pedido, venda, elegiveis, ja_devolvidas)


@router.post("/devolucao")
async def registrar_devolucao(request: Request, usuario: Usuario = Depends(pode_devolver)):
    dados_form = await request.form()
    marcadas = dados_form.getlist("pecas")
    form = dict(dados_form)
    form["marcadas"] = marcadas
    pedido = form.get("pedido", "")
    try:
        resultado = devolucao_service.registrar_devolucao(pedido, form, marcadas, usuario,
                                                          ip_do_cliente(request))
    except ErroNegocio as erro:
        # Mostra o formulário de novo (com a venda, se ela existir)
        try:
            venda, elegiveis, ja_devolvidas = devolucao_service.consultar_venda(pedido)
        except ErroNegocio:
            venda, elegiveis, ja_devolvidas = None, [], 0
        return pagina_devolucao(request, usuario, pedido, venda, elegiveis, ja_devolvidas,
                                form, erro.erros, erro.mensagem, 400)

    ids = ", ".join(str(i) for i in resultado["pecas"])
    adicionar_mensagem(request, f"Devolução do pedido {pedido} registrada. Peça(s): {ids}.")
    for peca_id in resultado["bloqueadas"]:  # RN18: alerta
        adicionar_mensagem(
            request, f"Atenção: a peça {peca_id} voltou pela segunda vez e foi BLOQUEADA. "
                     "Pode ter dano ou incompatibilidade. Confira antes de liberar.", "erro")
    return RedirectResponse("/estoque", status_code=303)


# ===========================================================================
# T05 DETALHE DA PEÇA (RF13) E CONDIÇÃO (RF12)
# ===========================================================================
@router.get("/pecas/{peca_id}")
def detalhe_peca(peca_id: int, request: Request, usuario: Usuario = Depends(pode_ver)):
    try:
        peca, eventos = estoque_service.detalhe_da_peca(peca_id)
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    ve_detalhes = tem_permissao(usuario, "ver_previsoes")
    return templates.TemplateResponse(
        request, "estoque/peca.html",
        {
            "titulo": f"Peça {peca.id}",
            "usuario": usuario,
            "peca": peca,
            # RN38: sem "ver previsões", nada de histórico (mostraria o motivo)
            "eventos": eventos if ve_detalhes else [],
            "ve_detalhes": ve_detalhes,
            "mudancas": estoque_service.mudancas_possiveis(peca.status),
            # Cartão "Estornar entrada": só com a permissão e se a peça não tiver história
            "pode_estornar": (tem_permissao(usuario, "gerenciar_produtos")
                              and estoque_service.pode_estornar(peca.id)),
        },
    )


@router.post("/pecas/{peca_id}/estornar")
async def estornar(peca_id: int, request: Request, usuario: Usuario = Depends(pode_estornar)):
    """Exclui uma peça lançada por engano na entrada (o service confere tudo de novo)."""
    form = await request.form()
    try:
        dados = estoque_service.estornar_peca(peca_id, form.get("motivo", ""), usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
        return RedirectResponse(f"/estoque/pecas/{peca_id}", status_code=303)
    adicionar_mensagem(request, f"Entrada estornada: peça {dados['id']} ({dados['codigo']} · {dados['nome']}) "
                                "excluída do estoque. O registro ficou no log.")
    return RedirectResponse("/estoque", status_code=303)


@router.post("/pecas/{peca_id}/condicao")
async def mudar_condicao(peca_id: int, request: Request, usuario: Usuario = Depends(pode_mudar_condicao)):
    form = await request.form()
    try:
        peca = estoque_service.alterar_condicao(peca_id, form.get("novo_status", ""),
                                                form.get("texto", ""), usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Peça {peca.id} atualizada.")
    return RedirectResponse(f"/estoque/pecas/{peca_id}", status_code=303)


# ===========================================================================
# VENDA DE BALCÃO (RF16, RN25 a RN28, RN37)
# ===========================================================================
@router.post("/pecas/{peca_id}/balcao")
def vender_no_balcao(peca_id: int, request: Request, usuario: Usuario = Depends(pode_vender_balcao)):
    try:
        venda, peca, viraram_drop = balcao_service.vender_no_balcao(peca_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Venda de balcão registrada: peça {peca.id} "
                                    f"({peca.produto.codigo_interno} · {peca.produto.nome}).")
        # RN37: o aviso só aparece para quem pode ver previsões (RN38)
        if viraram_drop and tem_permissao(usuario, "ver_previsoes"):
            pedidos = ", ".join(str(p) for p in viraram_drop)
            adicionar_mensagem(request, f"Atenção: a previsão do(s) pedido(s) {pedidos} passou para drop, "
                                        "porque a peça prevista foi vendida no balcão (RN37).", "aviso")
    return RedirectResponse("/estoque#balcao", status_code=303)


@router.post("/balcao/{venda_id}/cancelar")
def cancelar_balcao(venda_id: int, request: Request, usuario: Usuario = Depends(pode_cancelar_balcao)):
    try:
        _, pecas = balcao_service.cancelar_venda_balcao(venda_id, usuario, ip_do_cliente(request))
    except RegistroNaoEncontrado as erro:
        raise HTTPException(status_code=404, detail=erro.mensagem)
    except ErroNegocio as erro:
        adicionar_mensagem(request, erro.mensagem, "erro")
    else:
        adicionar_mensagem(request, f"Venda de balcão cancelada. Peça(s) {', '.join(pecas)} "
                                    "de volta para Disponível.")
    return RedirectResponse("/estoque#balcao", status_code=303)
