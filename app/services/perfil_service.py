"""
Regras dos perfis (RF18, RN42 a RN47).

- RN43: só se cria ou edita perfil de nível ABAIXO do seu.
- RN44: ninguém altera o próprio perfil nem concede uma permissão que não tem.
  Na edição, as permissões que o perfil já tinha e que o editor NÃO tem
  ficam como estão (ele não pode dar, então também não mexe nelas).
- RN45: o catálogo de permissões é fixo; só se marcam permissões que existem.
  Nome do perfil é único.
- RN46: perfil com usuários ativos não pode ser inativado.
- RN47: a tela inicial precisa ser uma tela que o perfil consegue abrir.
- RN42: o perfil Desenvolvedor (nível 1) fica protegido pela RN43, já que
  ninguém tem nível acima de 1.
"""
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database import transacao
from app.dependencias import nivel_abaixo
from app.models import Perfil, Permissao, Usuario
from app.services.erros import AcessoNegado, ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.telas import TELAS, tela_permitida
from app.validations.administracao import validar_perfil

MSG_CORRIJA = "Confira os campos destacados."
MSG_PROPRIO_PERFIL = "Você não pode alterar o próprio perfil."
MSG_NIVEL = "Você só pode gerenciar perfis de nível abaixo do seu."


def listar_perfis():
    with transacao() as sessao:
        return (
            sessao.query(Perfil)
            .options(selectinload(Perfil.permissoes), selectinload(Perfil.usuarios))
            .order_by(Perfil.nivel, Perfil.nome)
            .all()
        )


def catalogo_por_area():
    """As 16 permissões agrupadas por área, na ordem do catálogo (para a tela)."""
    with transacao() as sessao:
        permissoes = sessao.query(Permissao).order_by(Permissao.id).all()
    areas = {}
    for permissao in permissoes:
        areas.setdefault(permissao.area, []).append(permissao)
    return list(areas.items())


def perfis_atribuiveis(ator):
    """Perfis ativos que o usuário pode dar a alguém: só de nível abaixo do seu (RN42, RN43)."""
    with transacao() as sessao:
        return (
            sessao.query(Perfil)
            .filter(Perfil.ativo.is_(True), Perfil.nivel > ator.perfil.nivel)
            .order_by(Perfil.nivel, Perfil.nome)
            .all()
        )


def buscar_perfil(sessao, perfil_id):
    perfil = sessao.get(Perfil, perfil_id)
    if perfil is None:
        raise RegistroNaoEncontrado("Perfil não encontrado.")
    return perfil


def obter_perfil(perfil_id):
    with transacao() as sessao:
        perfil = buscar_perfil(sessao, perfil_id)
        perfil.permissoes  # carrega a lista antes de fechar a sessão
        return perfil


def conferir_pode_gerenciar(ator, perfil):
    """RN43 e RN44: barra o próprio perfil e perfis de nível igual ou acima."""
    if perfil.id == ator.perfil_id:
        raise AcessoNegado(MSG_PROPRIO_PERFIL)
    if not nivel_abaixo(ator, perfil.nivel):
        raise AcessoNegado(MSG_NIVEL)


def permissoes_do_ator(sessao, ator):
    """Códigos que o ator pode conceder. Desenvolvedor: o catálogo inteiro (RN42)."""
    if ator.perfil.nivel == 1:
        return {codigo for (codigo,) in sessao.query(Permissao.codigo).all()}
    return {p.codigo for p in ator.perfil.permissoes}


def salvar_perfil(formulario, codigos_marcados, ator, ip, perfil_id=None):
    """
    Cria (perfil_id vazio) ou edita um perfil.
    codigos_marcados: códigos das caixas de permissão marcadas na tela.
    """
    dados, erros = validar_perfil(formulario.get("nome"), formulario.get("nivel"),
                                  formulario.get("tela_inicial"))
    marcados = set(codigos_marcados)

    try:
        with transacao() as sessao:
            perfil = None
            if perfil_id:
                perfil = buscar_perfil(sessao, perfil_id)
                conferir_pode_gerenciar(ator, perfil)

            # RN43: o nível escolhido também precisa estar abaixo do de quem salva
            if dados["nivel"] and not nivel_abaixo(ator, dados["nivel"]):
                erros["nivel"] = "Escolha um nível abaixo do seu."

            # RN45: nome único (sem diferenciar maiúsculas)
            if dados["nome"]:
                repetido = sessao.query(Perfil).filter(
                    func.lower(Perfil.nome) == dados["nome"].lower())
                if perfil_id:
                    repetido = repetido.filter(Perfil.id != perfil_id)
                if repetido.first():
                    erros["nome"] = "Já existe um perfil com este nome."

            # RN45: só permissões do catálogo
            catalogo = {p.codigo: p for p in sessao.query(Permissao).all()}
            if marcados - set(catalogo):
                erros["permissoes"] = "Permissão inválida."

            # RN44: não concede o que não tem. As que o perfil já tinha e o ator
            # não tem são mantidas, mesmo que não venham marcadas (na tela elas
            # aparecem travadas e o navegador não envia caixa travada).
            minhas = permissoes_do_ator(sessao, ator)
            atuais = {p.codigo for p in perfil.permissoes} if perfil else set()
            if (marcados & set(catalogo)) - minhas - atuais:
                erros["permissoes"] = "Você não pode conceder permissões que não possui."
            finais = (marcados & minhas & set(catalogo)) | (atuais - minhas)

            # RN47: a tela inicial tem que ser acessível com as permissões finais
            if dados["tela_inicial"] in TELAS and not tela_permitida(dados["tela_inicial"], finais):
                erros["tela_inicial"] = "O perfil não tem permissão para abrir esta tela."

            if erros:
                raise ErroNegocio(MSG_CORRIJA, erros)

            if perfil is None:
                perfil = Perfil(ativo=True, **dados)
                sessao.add(perfil)
                acao, mudancas = "perfil_criado", [f"nome: {dados['nome']}, nível {dados['nivel']}"]
            else:
                acao = "perfil_editado"
                mudancas = []
                texto = aplicar_mudancas(perfil, dados)  # nome, nível e tela inicial
                if texto:
                    mudancas.append(texto)

            adicionadas = sorted(finais - atuais)
            removidas = sorted(atuais - finais)
            if adicionadas:
                mudancas.append("permissões adicionadas: " + ", ".join(adicionadas))
            if removidas:
                mudancas.append("permissões removidas: " + ", ".join(removidas))
            perfil.permissoes = [catalogo[c] for c in sorted(finais)]

            if not mudancas:
                return perfil  # nada mudou
            sessao.flush()  # garante o id do perfil novo para o log
            registrar_log(sessao, "auditoria", acao, usuario_id=ator.id, entidade="perfis",
                          entidade_id=perfil.id, detalhes="; ".join(mudancas), ip=ip)
            return perfil
    except IntegrityError:
        raise ErroNegocio(MSG_CORRIJA, {"nome": "Já existe um perfil com este nome."})


def alterar_situacao_perfil(perfil_id, ativo, ator, ip):
    """Inativa ou reativa. RN46: não inativa perfil com usuários ativos."""
    with transacao() as sessao:
        perfil = buscar_perfil(sessao, perfil_id)
        conferir_pode_gerenciar(ator, perfil)
        if perfil.ativo == ativo:
            return perfil
        if not ativo:
            ativos = sessao.query(func.count(Usuario.id)).filter(
                Usuario.perfil_id == perfil_id, Usuario.ativo.is_(True)).scalar()
            if ativos:
                raise ErroNegocio(
                    f"O perfil {perfil.nome} tem {ativos} usuário(s) ativo(s). "
                    "Inative os usuários ou troque o perfil deles antes de inativar o perfil.")
        perfil.ativo = ativo
        registrar_log(sessao, "auditoria", "perfil_reativado" if ativo else "perfil_inativado",
                      usuario_id=ator.id, entidade="perfis", entidade_id=perfil.id,
                      detalhes=f"nome: {perfil.nome}", ip=ip)
        return perfil
