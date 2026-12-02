"""
Tabelas do banco do Hibrix (área 10 do Miro / seção 9 do planejamento).

Cada classe abaixo vira uma tabela no MySQL. São 13 tabelas, 10 delas com
chave estrangeira (FK). Os valores de status são gravados como códigos sem
acento (ex.: "vendida_balcao"); o texto bonito ("Vendida no balcão") fica
nas telas.

Onde cada regra é garantida:
- No BANCO (este arquivo): campos obrigatórios (nullable=False), valores
  únicos (unique), FKs (vínculo com registro existente), listas fechadas de
  valores (Enum) e limites simples (CheckConstraint).
- Nos SERVICES (app/services/): regras que dependem de outras tabelas ou da
  sequência do processo, como a RN03 (código de um produto não pode ser igual
  ao de outro) e a RN13 (status sem pular etapa).

Nenhuma FK usa "ON DELETE CASCADE": o MySQL recusa apagar um registro que
tem dependentes. Isso protege a RN04 (com histórico, só inativa).
"""
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base

# ---------------------------------------------------------------------------
# Listas de valores permitidos (viram ENUM no MySQL)
# ---------------------------------------------------------------------------
STATUS_PECA = ("disponivel", "reservada", "enviada", "vendida_balcao", "avariada", "bloqueada")
MODELOS_PRODUTO = ("Brucke", "Reforcel")
CANAIS_VENDA = ("ml", "balcao")
ORIGENS_ENVIO = ("a_definir", "interno", "drop")
STATUS_VENDA = ("pendente", "separada", "pedida_fornecedor", "enviada", "cancelada", "concluida")
ORIGENS_IMPORTACAO = ("api", "planilha", "manual")
CONDICOES_DEVOLUCAO = ("apta", "avariada")
TIPOS_LOG = ("auditoria", "acesso", "seguranca")
NIVEIS_LOG = ("info", "aviso", "critico")


# ===========================================================================
# PERFIS E PERMISSÕES (RN24, RN42 a RN47)
# ===========================================================================
class Perfil(Base):
    __tablename__ = "perfis"
    __table_args__ = (
        # RN43: 1 = Desenvolvedor, 2 = Administrador, 3 = demais perfis
        CheckConstraint("nivel BETWEEN 1 AND 3", name="ck_perfis_nivel"),
    )

    id = Column(Integer, primary_key=True)
    nome = Column(String(50), nullable=False, unique=True)  # RN45: nome único
    nivel = Column(SmallInteger, nullable=False)
    tela_inicial = Column(String(30), nullable=False)  # RN47 (ex.: "envios", "estoque")
    ativo = Column(Boolean, nullable=False, default=True)

    permissoes = relationship("Permissao", secondary="perfil_permissoes")
    usuarios = relationship("Usuario", back_populates="perfil")


class Permissao(Base):
    """Catálogo fixo de 16 permissões (RN45). Preenchido pelo script de criação."""
    __tablename__ = "permissoes"

    id = Column(Integer, primary_key=True)
    codigo = Column(String(50), nullable=False, unique=True)  # ex.: "ver_custos"
    descricao = Column(String(120), nullable=False)
    area = Column(String(30), nullable=False)  # Envios, Vendas, Estoque...


class PerfilPermissao(Base):
    """Liga perfis a permissões (muitos para muitos). PK composta."""
    __tablename__ = "perfil_permissoes"

    perfil_id = Column(Integer, ForeignKey("perfis.id"), primary_key=True)
    permissao_id = Column(Integer, ForeignKey("permissoes.id"), primary_key=True)


# ===========================================================================
# USUÁRIOS (RF01, RF17, RN29, RN40)
# ===========================================================================
class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True)
    nome = Column(String(100), nullable=False)
    email = Column(String(120), nullable=False, unique=True)
    # RN40: guarda "pbkdf2_sha512$iteracoes$salt$hash" (ver app/security.py).
    # O salt já vai dentro deste texto, por isso não há coluna senha_salt.
    senha_hash = Column(String(255), nullable=False)
    # Autocadastro: vazio (NULL) = sem perfil, ou seja, sem nenhuma permissão.
    # ativo + sem perfil = aguardando aprovação; inativo + sem perfil = recusado.
    perfil_id = Column(Integer, ForeignKey("perfis.id"), nullable=True)
    ativo = Column(Boolean, nullable=False, default=True)  # RN29: inativo não loga
    criado_em = Column(DateTime, nullable=False, server_default=func.now())

    perfil = relationship("Perfil", back_populates="usuarios")


# ===========================================================================
# CADASTROS: FORNECEDORES E PRODUTOS (RF02, RF03, RN01 a RN05, RN39)
# ===========================================================================
class Fornecedor(Base):
    __tablename__ = "fornecedores"

    id = Column(Integer, primary_key=True)
    nome = Column(String(100), nullable=False, unique=True)
    contato = Column(String(150))
    ativo = Column(Boolean, nullable=False, default=True)  # RN04

    produtos = relationship("Produto", back_populates="fornecedor", passive_deletes="all")


class Produto(Base):
    __tablename__ = "produtos"
    __table_args__ = (
        # RN01: código do fabricante é único dentro do mesmo fornecedor
        UniqueConstraint("fornecedor_id", "codigo_fabricante", name="uq_produtos_fornecedor_codfab"),
        CheckConstraint("custo_padrao > 0", name="ck_produtos_custo_padrao"),  # RN05
    )

    id = Column(Integer, primary_key=True)
    # RN01: único entre todos os produtos. RN02: gravado já normalizado (FT4042)
    codigo_interno = Column(String(30), nullable=False, unique=True)
    codigo_fabricante = Column(String(30), nullable=False, index=True)
    nome = Column(String(150), nullable=False)
    modelo = Column(Enum(*MODELOS_PRODUTO, name="modelo_produto"))  # vazio = sem modelo
    sob_encomenda = Column(Boolean, nullable=False, default=False)  # RN36, RN39
    custo_padrao = Column(Numeric(10, 2), nullable=False)
    fornecedor_id = Column(Integer, ForeignKey("fornecedores.id"), nullable=False)
    ativo = Column(Boolean, nullable=False, default=True)  # RN04

    fornecedor = relationship("Fornecedor", back_populates="produtos")
    pecas = relationship("Peca", back_populates="produto", passive_deletes="all")


# ===========================================================================
# ESTOQUE: CADA PEÇA FÍSICA (RF04, RF12, RF13, RN08, RN18 a RN20)
# ===========================================================================
class Peca(Base):
    __tablename__ = "pecas"
    __table_args__ = (
        CheckConstraint("custo > 0", name="ck_pecas_custo"),  # RN05
        CheckConstraint("qtd_retornos >= 0", name="ck_pecas_qtd_retornos"),
    )

    id = Column(Integer, primary_key=True)
    produto_id = Column(Integer, ForeignKey("produtos.id"), nullable=False)
    custo = Column(Numeric(10, 2), nullable=False)
    status = Column(Enum(*STATUS_PECA, name="status_peca"), nullable=False,
                    default="disponivel", index=True)
    descricao_avaria = Column(Text)  # obrigatória quando Avariada (validado no service)
    qtd_retornos = Column(Integer, nullable=False, default=0)  # 2 = Bloqueada (RN18)
    data_entrada = Column(DateTime, nullable=False, server_default=func.now())

    produto = relationship("Produto", back_populates="pecas")


# ===========================================================================
# CONTAS DO MERCADO LIVRE (RF06, RN23, RN31 a RN33, RN41)
# ===========================================================================
class ContaML(Base):
    __tablename__ = "contas_ml"

    id = Column(Integer, primary_key=True)
    apelido = Column(String(50), nullable=False, unique=True)
    seller_id = Column(BigInteger, nullable=False, unique=True)  # RN33
    # RN41: tokens só no banco, nunca em telas ou logs
    access_token = Column(Text)
    refresh_token = Column(Text)
    expira_em = Column(DateTime)
    ativa = Column(Boolean, nullable=False, default=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)  # quem conectou


# ===========================================================================
# IMPORTAÇÕES E SINCRONIZAÇÕES (RF07, RF15, RN21, RN22, RN32)
# ===========================================================================
class Importacao(Base):
    __tablename__ = "importacoes"
    __table_args__ = (
        CheckConstraint("qtd_importadas >= 0 AND qtd_ignoradas >= 0", name="ck_importacoes_qtds"),
    )

    id = Column(Integer, primary_key=True)
    origem = Column(Enum(*ORIGENS_IMPORTACAO, name="origem_importacao"), nullable=False)
    data_hora = Column(DateTime, nullable=False, server_default=func.now())
    qtd_importadas = Column(Integer, nullable=False, default=0)
    qtd_ignoradas = Column(Integer, nullable=False, default=0)
    relatorio = Column(Text)  # linhas ignoradas e motivo de cada uma
    conta_ml_id = Column(Integer, ForeignKey("contas_ml.id"))  # vazio na carga de estoque
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)


# ===========================================================================
# VENDAS: ML E BALCÃO (RF06 a RF11, RF16, RN06 a RN15, RN25, RN26)
# ===========================================================================
class Venda(Base):
    __tablename__ = "vendas"
    __table_args__ = (
        CheckConstraint("quantidade >= 1", name="ck_vendas_quantidade"),
        # RN11: data limite não pode ser anterior à data da venda
        CheckConstraint(
            "data_limite_envio IS NULL OR data_limite_envio >= DATE(data_venda)",
            name="ck_vendas_data_limite",
        ),
        # Índice para montar a lista "Envios de amanhã" (RN12) rapidamente
        Index("ix_vendas_status_data_limite", "status", "data_limite_envio"),
    )

    id = Column(Integer, primary_key=True)
    canal = Column(Enum(*CANAIS_VENDA, name="canal_venda"), nullable=False)
    # RN06: número do pedido único. Vazio (NULL) na venda de balcão;
    # o MySQL permite vários NULL numa coluna UNIQUE.
    pedido_ml = Column(BigInteger, unique=True)
    pack_id = Column(BigInteger, index=True)  # RN06: evita duplicar API x planilha
    sku_venda = Column(String(30))  # como veio do ML, já normalizado (RN02)
    quantidade = Column(Integer, nullable=False, default=1)
    data_venda = Column(DateTime, nullable=False)
    data_limite_envio = Column(Date)  # vazio na venda de balcão
    origem_envio = Column(Enum(*ORIGENS_ENVIO, name="origem_envio"), nullable=False,
                          default="a_definir")  # RN35
    status = Column(Enum(*STATUS_VENDA, name="status_venda"), nullable=False,
                    default="pendente")  # RN13; balcão nasce "concluida" (RN26)
    # Vazio quando o SKU não tem produto cadastrado (RN07 -> vai por drop)
    produto_id = Column(Integer, ForeignKey("produtos.id"))
    importacao_id = Column(Integer, ForeignKey("importacoes.id"))  # só ML
    conta_ml_id = Column(Integer, ForeignKey("contas_ml.id"))  # só ML (RN31)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))  # quem registrou (RN26)
    criado_em = Column(DateTime, nullable=False, server_default=func.now())
    atualizado_em = Column(DateTime, nullable=False, server_default=func.now(),
                           onupdate=func.now())
    # Venda do ML cancelada: quando foi dada baixa no sistema interno da loja (2ERP).
    # Vazio = baixa ainda não feita (seção "Canceladas" da T02). Quem fez fica no log.
    baixa_loja_em = Column(DateTime)

    produto = relationship("Produto")
    conta_ml = relationship("ContaML")
    alocacoes = relationship("Alocacao", back_populates="venda")


class Alocacao(Base):
    """
    Qual peça física atende qual venda (RN08, RN10, RN35).
    Uma venda com quantidade 2 tem 2 linhas aqui. Ao longo do tempo a mesma
    peça aparece em várias vendas (vendida, devolvida, vendida de novo), o que
    forma o histórico da T05. Também liga a venda de balcão à peça (RF16).
    Ao cancelar a venda (RN14) a linha é apagada e a peça volta a Disponível.
    """
    __tablename__ = "alocacoes"
    __table_args__ = (
        UniqueConstraint("venda_id", "peca_id", name="uq_alocacoes_venda_peca"),
    )

    id = Column(Integer, primary_key=True)
    venda_id = Column(Integer, ForeignKey("vendas.id"), nullable=False)
    peca_id = Column(Integer, ForeignKey("pecas.id"), nullable=False, index=True)
    data_reserva = Column(DateTime, nullable=False, server_default=func.now())

    venda = relationship("Venda", back_populates="alocacoes")
    peca = relationship("Peca")


# ===========================================================================
# DEVOLUÇÕES (RF05, RN16 a RN18)
# ===========================================================================
class Devolucao(Base):
    __tablename__ = "devolucoes"

    id = Column(Integer, primary_key=True)
    venda_id = Column(Integer, ForeignKey("vendas.id"), nullable=False)
    peca_id = Column(Integer, ForeignKey("pecas.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    motivo = Column(String(200), nullable=False)
    condicao = Column(Enum(*CONDICOES_DEVOLUCAO, name="condicao_devolucao"), nullable=False)
    descricao_avaria = Column(Text)  # obrigatória quando condicao = avariada
    data_entrada = Column(DateTime, nullable=False, server_default=func.now())


# ===========================================================================
# LOG DE ACESSO, SEGURANÇA E AUDITORIA (RF19, RF20, RN49 a RN53)
# ===========================================================================
class Log(Base):
    """
    Somente inserção (RN50): nenhuma rota faz UPDATE ou DELETE aqui.
    Nunca guarda senha, token, Client Secret nem dados de compradores (RN52).
    """
    __tablename__ = "logs"
    __table_args__ = (
        # RN49: contar logins errados do mesmo e-mail nos últimos 15 minutos
        Index("ix_logs_email_data", "email_tentado", "data_hora"),
    )

    id = Column(BigInteger, primary_key=True)
    data_hora = Column(DateTime, nullable=False, server_default=func.now())
    tipo = Column(Enum(*TIPOS_LOG, name="tipo_log"), nullable=False)
    nivel = Column(Enum(*NIVEIS_LOG, name="nivel_log"), nullable=False, default="info")
    usuario_id = Column(Integer, ForeignKey("usuarios.id"))  # vazio em login com falha
    email_tentado = Column(String(120))
    acao = Column(String(60), nullable=False)  # ex.: "login_falha", "venda_cancelada"
    entidade = Column(String(40))  # ex.: "vendas"
    entidade_id = Column(Integer)
    detalhes = Column(Text)
    ip = Column(String(45))  # 45 caracteres cabe um IPv6
