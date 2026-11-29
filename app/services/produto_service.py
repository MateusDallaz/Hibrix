"""
Regras dos produtos (RF03, RN01 a RN05, RN39).

- RN02: os dois códigos são normalizados antes de gravar (validations/cadastros.py).
- RN01 + RN03: nenhum código do produto pode ser igual a um código (interno
  OU do fabricante) de outro produto. Assim, quando o SKU de uma venda chegar,
  ele casa com no máximo um produto e o cruzamento nunca fica ambíguo.
  O mesmo produto pode ter código interno igual ao do fabricante.
- RN04: fornecedor inativo não recebe produto novo. Produto com histórico
  (peças ou vendas) não é excluído, só inativado.
- RN05: custo padrão maior que zero.
- RN27: quem não tem "ver custos" não vê nem altera o custo padrão. Na edição
  o custo atual é mantido; um produto novo precisa de custo, então só quem
  tem a permissão consegue cadastrá-lo.
"""
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.database import transacao
from app.dependencias import tem_permissao
from app.models import Fornecedor, Peca, Produto, Venda
from app.services.erros import ErroNegocio, RegistroNaoEncontrado
from app.services.log_service import aplicar_mudancas, registrar_log
from app.validations.cadastros import normalizar_codigo, validar_produto

MSG_CORRIJA = "Confira os campos destacados."


def listar_produtos(busca="", fornecedor_id=None, situacao="ativos"):
    """
    Lista com filtros da T06:
    - busca: parte do nome ou de um dos códigos (o código é normalizado,
      então buscar "ft-40" encontra "FT4042")
    - fornecedor_id: só os produtos desse fornecedor
    - situacao: "ativos", "inativos" ou "todos"
    """
    with transacao() as sessao:
        consulta = sessao.query(Produto).options(joinedload(Produto.fornecedor))

        busca = (busca or "").strip()
        if busca:
            codigo = normalizar_codigo(busca)
            condicoes = [Produto.nome.ilike(f"%{busca}%")]
            if codigo:
                condicoes.append(Produto.codigo_interno.contains(codigo))
                condicoes.append(Produto.codigo_fabricante.contains(codigo))
            consulta = consulta.filter(or_(*condicoes))
        if fornecedor_id:
            consulta = consulta.filter(Produto.fornecedor_id == fornecedor_id)
        if situacao == "ativos":
            consulta = consulta.filter(Produto.ativo.is_(True))
        elif situacao == "inativos":
            consulta = consulta.filter(Produto.ativo.is_(False))

        return consulta.order_by(Produto.codigo_interno).all()


def pecas_disponiveis_por_produto():
    """
    Coluna "Em estoque" da T06: quantas peças Disponíveis cada produto tem.

    Cada unidade física continua sendo uma linha da tabela pecas, com ID
    próprio, para rastrear as devoluções por unidade (RN16 a RN18). A
    quantidade NÃO é guardada no banco: é contada na hora, numa consulta só
    para todos os produtos (GROUP BY), sem uma consulta por produto:

        SELECT produto_id, COUNT(id) FROM pecas
        WHERE status = 'disponivel' GROUP BY produto_id

    Devolve {produto_id: quantidade}. Produto sem peça disponível não aparece
    no resultado; a tela mostra 0 nesse caso.
    """
    with transacao() as sessao:
        return dict(
            sessao.query(Peca.produto_id, func.count(Peca.id))
            .filter(Peca.status == "disponivel")
            .group_by(Peca.produto_id)
            .all()
        )


def buscar_produto(sessao, produto_id):
    produto = sessao.get(Produto, produto_id)
    if produto is None:
        raise RegistroNaoEncontrado("Produto não encontrado.")
    return produto


def obter_produto(produto_id):
    with transacao() as sessao:
        return buscar_produto(sessao, produto_id)


def produto_com_codigo(sessao, codigo, ignorar_produto_id=None):
    """
    RN03: procura OUTRO produto que já use este código, seja como código
    interno ou como código do fabricante.
    """
    consulta = sessao.query(Produto).filter(
        or_(Produto.codigo_interno == codigo, Produto.codigo_fabricante == codigo))
    if ignorar_produto_id:
        consulta = consulta.filter(Produto.id != ignorar_produto_id)
    return consulta.first()


MSG_SEM_CUSTO = ("Cadastrar um produto novo exige informar o custo padrão. Peça a um "
                 "usuário com a permissão \"ver custos e valor do estoque\".")


def salvar_produto(formulario, usuario, ip, produto_id=None):
    """
    Cria (produto_id vazio) ou edita um produto.
    formulario: dicionário com os campos que vieram da tela.
    """
    # RN27: sem "ver custos", o custo que veio da tela é ignorado (mesmo que
    # alguém o envie montando a requisição à mão). Na edição vale o custo
    # atual; produto novo não pode ser criado sem custo.
    if not tem_permissao(usuario, "ver_custos"):
        if not produto_id:
            raise ErroNegocio(MSG_SEM_CUSTO)
        atual = obter_produto(produto_id)
        formulario = {**formulario, "custo_padrao": str(atual.custo_padrao)}

    dados, erros = validar_produto(
        formulario.get("codigo_interno"), formulario.get("codigo_fabricante"),
        formulario.get("nome"), formulario.get("fornecedor_id"), formulario.get("modelo"),
        formulario.get("custo_padrao"), formulario.get("sob_encomenda"),
    )
    if erros:
        raise ErroNegocio(MSG_CORRIJA, erros)

    try:
        with transacao() as sessao:
            produto = buscar_produto(sessao, produto_id) if produto_id else None

            # RN01 + RN03: cada código não pode estar em uso por outro produto
            for campo in ("codigo_interno", "codigo_fabricante"):
                outro = produto_com_codigo(sessao, dados[campo], produto_id)
                if outro:
                    erros[campo] = (f"O código {dados[campo]} já é usado pelo produto "
                                    f"{outro.codigo_interno} ({outro.nome}).")

            # RN04: fornecedor tem que existir e estar ativo para receber produto.
            # Na edição, só confere se o fornecedor foi trocado (um produto antigo
            # de fornecedor inativo pode continuar sendo editado).
            fornecedor = sessao.get(Fornecedor, dados["fornecedor_id"])
            trocou_fornecedor = produto is None or produto.fornecedor_id != dados["fornecedor_id"]
            if fornecedor is None:
                erros["fornecedor_id"] = "Fornecedor não encontrado."
            elif trocou_fornecedor and not fornecedor.ativo:
                erros["fornecedor_id"] = "Fornecedor inativo não pode receber produtos."

            if erros:
                raise ErroNegocio(MSG_CORRIJA, erros)

            if produto:
                mudancas = aplicar_mudancas(produto, dados)
                if not mudancas:
                    return produto
                acao = "produto_editado"
            else:
                produto = Produto(ativo=True, **dados)
                sessao.add(produto)
                sessao.flush()  # INSERT agora, para ter o id no log
                mudancas = f"{produto.codigo_interno} / {produto.codigo_fabricante} - {produto.nome}"
                acao = "produto_criado"

            registrar_log(sessao, "auditoria", acao, usuario_id=usuario.id,
                          entidade="produtos", entidade_id=produto.id,
                          detalhes=mudancas, ip=ip)
            return produto
    except IntegrityError:
        # Segunda barreira: os UNIQUE do banco (RN01) pegam o caso raro de
        # duas pessoas salvarem o mesmo código ao mesmo tempo
        raise ErroNegocio("Já existe um produto com um destes códigos.")


def alterar_situacao_produto(produto_id, ativo, usuario, ip):
    """Inativa ou reativa. Reativar exige fornecedor ativo (RN04)."""
    with transacao() as sessao:
        produto = buscar_produto(sessao, produto_id)
        if produto.ativo == ativo:
            return produto
        if ativo and not produto.fornecedor.ativo:
            raise ErroNegocio(
                f"O fornecedor {produto.fornecedor.nome} está inativo. "
                "Reative o fornecedor antes de reativar o produto.")
        produto.ativo = ativo
        registrar_log(sessao, "auditoria", "produto_reativado" if ativo else "produto_inativado",
                      usuario_id=usuario.id, entidade="produtos", entidade_id=produto.id,
                      detalhes=produto.codigo_interno, ip=ip)
        return produto


def excluir_produto(produto_id, usuario, ip):
    """RN04: só exclui produto sem peças e sem vendas; senão, orienta a inativar."""
    with transacao() as sessao:
        produto = buscar_produto(sessao, produto_id)
        tem_pecas = sessao.query(Peca.id).filter(Peca.produto_id == produto_id).first()
        tem_vendas = sessao.query(Venda.id).filter(Venda.produto_id == produto_id).first()
        if tem_pecas or tem_vendas:
            raise ErroNegocio(
                f"O produto {produto.codigo_interno} tem peças ou vendas registradas e não "
                "pode ser excluído. Use \"Inativar\".")

        codigo = produto.codigo_interno
        sessao.delete(produto)
        registrar_log(sessao, "auditoria", "produto_excluido", usuario_id=usuario.id,
                      entidade="produtos", entidade_id=produto_id, detalhes=codigo, ip=ip)
        return codigo
