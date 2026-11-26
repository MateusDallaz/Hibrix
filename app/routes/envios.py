"""
Rotas da T02 Envios de amanhã (RF10, RN12, RN34, RN35).

- GET  /envios?data=AAAA-MM-DD → a lista do dia de coleta (padrão: próximo dia útil)
- POST /envios/reservar        → reserva as peças para a coleta escolhida

A data pode ser trocada na tela para o caso de feriado municipal, que a
biblioteca holidays não conhece (RN12).
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from app.datas import hoje
from app.dependencias import exigir_permissao, ip_do_cliente, tem_permissao
from app.jinja import templates
from app.mensagens import adicionar_mensagem
from app.models import Usuario
from app.services import venda_service
from app.services.coleta_service import proximo_dia_coleta
from app.validations.vendas import converter_data

router = APIRouter(prefix="/envios")


def dia_da_coleta(texto):
    """
    Lê a data da tela. Vazia, inválida ou que não esteja no futuro → próximo
    dia de coleta. Devolve (data, aviso ou None).
    """
    if not texto:
        return proximo_dia_coleta(), None
    dia = converter_data(texto)
    if dia is None or dia <= hoje():
        return proximo_dia_coleta(), "Data inválida: a coleta precisa ser uma data futura."
    return dia, None


@router.get("")
def envios(request: Request, data: str = "", usuario: Usuario = Depends(exigir_permissao("ver_envios"))):
    dia, aviso = dia_da_coleta(data)
    # RN38: o bloco "Próximos dias" só para quem tem "ver previsões"
    com_previsao = tem_permissao(usuario, "ver_previsoes")
    lista = venda_service.lista_de_envios(dia, com_previsao)
    return templates.TemplateResponse(
        request, "envios.html",
        {
            "titulo": "Envios de amanhã",
            "usuario": usuario,
            "dia": dia,
            "hoje": hoje(),
            "eh_padrao": dia == proximo_dia_coleta(),
            "aviso": aviso,
            "com_previsao": com_previsao,
            **lista,
        },
    )


@router.post("/reservar")
async def reservar(request: Request, usuario: Usuario = Depends(exigir_permissao("sincronizar_vendas"))):
    """
    Reserva para a coleta (J1, passo 3). Usa a permissão de sincronizar vendas,
    porque no fluxo normal a reserva acontece logo depois da sincronização.
    """
    formulario = await request.form()
    dia, aviso = dia_da_coleta(formulario.get("data", ""))
    if aviso:
        adicionar_mensagem(request, aviso, "erro")
        return RedirectResponse("/envios", status_code=303)

    resumo = venda_service.reservar_para_coleta(dia, usuario, ip_do_cliente(request))
    if any(resumo.values()):
        texto = f"Reservas feitas: {resumo['interno']} interno, {resumo['drop']} drop"
        if resumo["sem_cadastro"]:
            texto += f" ({resumo['sem_cadastro']} com SKU sem cadastro)"
        adicionar_mensagem(request, texto + ".")
    else:
        adicionar_mensagem(request, "Nenhuma venda aguardando reserva para esta coleta.", "aviso")
    return RedirectResponse(f"/envios?data={dia.isoformat()}", status_code=303)
