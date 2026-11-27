# Roteiro da homologação — Hibrix

Guia para a Apresentação 2 (DIRETRIZES, seção 8). O professor pode pedir:
- uma funcionalidade qualquer;
- uma operação com dados válidos e outra com dados inválidos;
- onde uma regra está no código;
- uma tabela e os seus relacionamentos;
- o que o sistema não faz e por quê.

Tempo estimado da demonstração completa: 25 a 30 minutos.

---

## 1. Preparação (na véspera)

1. Inicie o XAMPP (MySQL) e confira o `.env` local.
2. Use um banco limpo, para as planilhas de teste não esbarrarem em vendas já cadastradas (RN06):
   - crie `teste_hibrix` de novo no phpMyAdmin (utf8mb4_unicode_ci);
   - rode `python -m scripts.criar_banco`. Ele cria as tabelas, as 16 permissões, os 3 perfis, os fornecedores e o Desenvolvedor.
3. Gere as planilhas com a data do dia: `python -m scripts.gerar_planilhas_teste`.
4. Suba o sistema: `python -m uvicorn app.main:app --reload`.
5. Logado como Desenvolvedor, prepare:
   - **Usuários:** um Administrador (`admin2@teste.com`) e um Vendedor (`vendedor@teste.com`). Use senhas com 1 caractere especial (RN48).
   - **Conta do ML:** `CONTA TESTE`, número `123456789`.
   - **Produtos:** os da tabela de [modelos/LEIAME.md](modelos/LEIAME.md) (FT4042 com 3 peças, FT5100 com 1 e FT6200 com 0), mais **FT7000** "Kit de demonstração" com **1 peça**, para mostrar a devolução.
6. **Não importe as planilhas ainda.** A importação é parte da demonstração.
7. Deixe abertos o VS Code (com o projeto), o phpMyAdmin e o Miro.

---

## 2. Demonstração, na ordem das jornadas

Em cada passo: o que fazer, o que deve aparecer e a regra que comprova.

### 2.1 Login e segurança (T01)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Entrar como Vendedor | Vai direto para a tela Estoque (tela inicial do perfil) | RN47 |
| Vendedor digita `/vendas` ou `/administracao` na barra de endereço | 403 "Acesso não permitido para o seu perfil" e registro no log | RN24 |
| Vendedor no Estoque | Não vê custos nem valor; peça reservada aparece como "Indisponível" | RN27, RN38 |
| Errar a senha 5 vezes com o mesmo e-mail | Login bloqueado por 15 min, com mensagem genérica | RN49 |
| Mostrar a senha no banco (`usuarios.senha_hash`) | Só o hash PBKDF2, nunca a senha | RN40 |

> Depois do bloqueio, use outro e-mail para continuar. O bloqueio é por e-mail.

### 2.2 Cadastros (T06)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Cadastrar produto com código `ft - 9000` | Salva como `FT9000` | RN02 |
| Cadastrar outro produto com código do fabricante igual ao código interno de um existente (ex.: `FT4042`) | Erro no campo | RN03 |
| Custo `0` ou vazio | Erro no campo | RN05 |
| Código terminando em X | Sugere marcar "sob encomenda" | RN39 |
| Excluir um produto com peças | Não deixa excluir, só inativar | RN04 |
| Dar entrada de 2 peças | Aparecem no Estoque como Disponíveis, com o custo padrão | RF04 (entrada manual) |

### 2.3 Jornada J1: preparar a coleta (T03 → T02)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Importar `vendas-teste-invalida.xlsx` | Planilha rejeitada inteira, mostra a coluna que falta, nada gravado | RN21, RN22 |
| Importar sem escolher a conta | Erro no campo "Conta do ML" | RN31 |
| Importar `vendas-teste-1.xlsx` | 7 importadas, 3 ignoradas; reserva 3 interno e 3 drop | RN06–RN10 |
| Abrir "Ver linhas" no histórico | Motivos: Full, cancelada nunca cadastrada, sem SKU | RF15, RN21 |
| Abrir Envios de amanhã (T02) | Interno: …001, …002 (SKU `BK - 1020` achou o FT4042), …005 (atrasada, em destaque). Drop: …003 (2 unidades, 1 peça, não divide), …004 (SKU sem cadastro), …007 | RN07, RN10, RN12 |
| Bloco Próximos dias | …006 prevista como interno, sem reserva | RN34, RN35 |
| Importar `vendas-teste-2.xlsx` | 1 nova, 1 cancelada; …002 não duplica; a peça da …001 volta a Disponível; a …006 passa para drop na previsão | RN06, RN09, RN14 |
| Venda manual com data limite antes da data da venda | Erro no campo | RN11 |
| Venda manual com pedido já cadastrado | "Este pedido já está cadastrado" | RN06 |
| Marcar uma venda interna como Enviada sem passar por Separada | Não existe o botão. Se forçar o POST, o backend recusa | RN13 |
| Cancelar uma venda Enviada | Recusado | RN14 |

### 2.4 Venda de balcão (T04)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Antes: Administrador dá entrada de 1 peça de FT5100 (T06) | Na T02, a …006 volta a ser prevista como interno, com essa peça nova | RN34 |
| Vendedor vende essa peça Disponível do FT5100 no balcão | Venda Concluída; a peça sai do estoque e do valor | RN25, RN26 |
| Administrador vê o aviso de que a previsão da …006 passou para drop; o Vendedor não vê | Aviso só com "ver previsões", e fica no log | RN37, RN38 |
| Tentar vender uma peça Reservada | "indisponível", sem dizer o motivo | RN25, RN38 |
| Vendedor tenta cancelar a venda de balcão | Sem o botão; a rota responde 403 | RN28 |
| Administrador cancela | A peça volta a Disponível | RN28 |

### 2.5 Jornada J2: devolução e segundo retorno (T04, T05)
Use o FT7000 (1 peça só, então é sempre a mesma unidade):
1. Venda manual de FT7000 com data limite no próximo dia útil → Interno → Separada → Enviada.
2. Registrar devolução pelo número do pedido, condição **Apta** → a peça volta a Disponível com 1 retorno (RN17).
3. Outra venda manual de FT7000 → a mesma peça é reservada → Separada → Enviada.
4. Nova devolução → a peça fica **Bloqueada** e aparece o alerta de possível dano ou incompatibilidade (RN18).
5. Detalhe da peça (T05): linha do tempo com as 2 vendas e as 2 devoluções (RF13). Liberar com justificativa (RF12).

Casos inválidos:
- devolução de venda que não está Enviada → recusada (RN16);
- condição Avariada sem descrição → erro no campo (RN16).

### 2.6 Valor do estoque (T04)
- Resumo por fornecedor e total, com avariadas e bloqueadas à parte (RN20).
- Mostre que a peça enviada não conta e que a vendida no balcão também não.

### 2.7 Perfis e usuários (T07)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Administrador tenta editar o Desenvolvedor ou criar perfil de nível 1 ou 2 | Recusado | RN42, RN43 |
| Administrador tenta mudar o próprio perfil | Recusado | RN44 |
| Inativar o perfil Vendedor com usuário ativo | Recusado | RN46 |
| Inativar o usuário Vendedor e tentar entrar com ele | Login recusado | RN29 |

### 2.8 Log (sem tela, de propósito: fora do escopo)
No phpMyAdmin:
```sql
SELECT data_hora, tipo, nivel, acao, detalhes, ip
FROM logs ORDER BY id DESC LIMIT 30;
```
O que mostrar:
- os acessos negados, o bloqueio, a importação, o cancelamento e a venda de balcão aparecem (RN51);
- nenhuma senha, token ou dado de comprador aparece (RN52);
- nenhuma rota faz UPDATE ou DELETE em `logs` (RN50).

---

## 3. "Onde está essa regra no código?"

Padrão de todas as funcionalidades:
1. A **rota** (`app/routes/`) confere a permissão.
2. A **validação** (`app/validations/`) devolve os dados e os erros.
3. O **service** (`app/services/`) aplica a regra e grava com `transacao()`, junto com o log.
4. O **template** (`templates/`) mostra o resultado.

| Regra | Arquivo e função |
|---|---|
| RN02 normalizar código | `app/validations/cadastros.py` → `normalizar_codigo` |
| RN01/RN03 códigos únicos | `app/services/produto_service.py` → `produto_com_codigo`, `salvar_produto` |
| RN06 pedido único (pedido x pacote) | `venda_service.numero_ja_usado`, `importacao_service.vendas_com_numero` |
| RN07 SKU pelos dois códigos | `app/services/cruzamento_service.py` → `encontrar_produto` |
| RN08–RN10, RN35, RN36 reserva | `cruzamento_service.reservar_vendas` |
| RN34 previsão sem gravar | `cruzamento_service.prever_vendas` |
| RN12 dia de coleta | `app/services/coleta_service.py` → `proximo_dia_coleta` |
| RN13 status sem pular | `venda_service.PROXIMO_STATUS`, `avancar_status` |
| RN14 cancelar e liberar peças | `venda_service.cancelar_na_sessao` |
| RN16–RN18 devolução e bloqueio | `app/services/devolucao_service.py` → `registrar_devolucao` (`RETORNOS_PARA_BLOQUEAR = 2`) |
| RN20 valor do estoque | `app/services/estoque_service.py` → `resumo_do_valor` |
| RN21 planilha | `app/services/planilha_vendas_ml.py` → `conferir_colunas`, `interpretar_situacao` |
| RN22/RN53 transação + log | `app/database.py` → `transacao`; `app/services/log_service.py` → `registrar_log` |
| RN24 permissão em toda rota | `app/dependencias.py` → `exigir_permissao`, `negar_acesso` |
| RN25–RN28, RN37 balcão | `app/services/balcao_service.py` |
| RN40 hash da senha | `app/security.py` → `gerar_hash_senha`, `verificar_senha` |
| RN43/RN44 níveis | `app/dependencias.py` → `nivel_abaixo`; `perfil_service` e `usuario_service` → `conferir_pode_gerenciar` |
| RN48 senha | `app/validations/usuario.py` → `senha_valida` |
| RN49 bloqueio de login | `app/services/auth_service.py` → `email_bloqueado` (`MAX_TENTATIVAS`, `JANELA_TENTATIVAS`) |

**Tabelas (13, em `app/models.py`):**
- perfis, permissoes, perfil_permissoes, usuarios;
- fornecedores, produtos, pecas;
- contas_ml, importacoes, vendas, alocacoes, devolucoes;
- logs.

Relacionamentos principais:
- produto 1–N peças;
- venda N–N peças, por meio de `alocacoes`, que guarda o histórico de cada unidade;
- devolução → venda e peça;
- venda → conta do ML e importação;
- perfil N–N permissões.

---

## 4. Perguntas prováveis

- **Por que a sincronização com a API (RF06) não está pronta?** O ML ainda não liberou a criação da aplicação no painel de desenvolvedor, e isso não depende de mim. A importação da planilha (RF07) entrega o mesmo resultado: as vendas entram, não duplicam e os cancelamentos são atualizados. O código da integração está preparado para entrar quando o ML liberar.
- **Por que a previsão não é gravada?** Uma venda futura ainda pode ser cancelada pelo comprador. Se a peça ficasse presa, não poderia ser vendida no balcão (RN34).
- **Por que uma venda de 2 unidades não é dividida?** Mandar parte do estoque e parte do fornecedor viraria dois envios para o mesmo pedido (RN10, fora do escopo).
- **Por que a hora vem do Python e não do MySQL?** A AlwaysData roda em UTC. `app/datas.py` deixa tudo no horário de Brasília, e o bloqueio de login compara horas do mesmo relógio.
- **O que acontece se a importação der erro no meio?** `transacao()` desfaz tudo (RN22).
- **Como o Desenvolvedor recupera a senha?** Pelo terminal, com `python -m scripts.redefinir_senha`, porque pela tela ninguém tem nível acima dele (RN42).
- **Onde ficam as senhas do banco e as chaves?** No `.env`, fora do Git. O `.env.example` não tem valores reais (RN41).

---

## 5. O que o sistema não faz nesta versão (e por quê)

| Não faz | Por quê |
|---|---|
| Sincronização automática e webhooks | Exige tarefa agendada e endpoint público; fica fora do prazo |
| Alterar dados no ML | O sistema só lê |
| Pedido automático ao fornecedor | Fora do escopo aprovado |
| Financeiro e nota fiscal | Já são feitos em outro sistema |
| Tela de logs | Fica para uma versão futura; o log está no banco |
| Multiempresa e outros marketplaces | Possibilidade futura; por isso o nome não é preso ao ML |

---

## 6. Diferenças em relação ao Miro aprovado (mostrar que estão documentadas)

| Mudança | Motivo |
|---|---|
| RF04: estoque inicial por **entrada manual** (botão Entrada no produto), e não por planilha | A planilha atual da loja está desatualizada; a contagem física é mais confiável |
| RF06 pendente; vendas pela planilha | O ML não liberou o painel de desenvolvedor |
| Vendas Full ignoradas na planilha | O ML despacha do centro dele; a peça não sai da loja |
| "Entregue na próxima coleta" vira venda atrasada | O relatório real do ML mostrou esse texto |
| Pacote com mais de um produto na planilha: os outros itens entram pela venda manual | A planilha traz uma linha só para o pacote |
| Conta do ML obrigatória também na venda manual | RN31: toda venda do ML fica ligada à conta |
| RN37: aviso na tela só para quem tem "ver previsões"; sempre fica no log | O Vendedor não deve ver previsões (RN38) |

> Antes da homologação, essas mudanças precisam estar no `docs/PLANEJAMENTO.md` e no Miro.
