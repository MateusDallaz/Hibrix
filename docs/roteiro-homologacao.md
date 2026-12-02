# Roteiro da homologação — Hibrix

Guia para a Apresentação 2 (DIRETRIZES, seção 8). O professor pode pedir:
- uma funcionalidade qualquer;
- uma operação com dados válidos e outra com dados inválidos;
- onde uma regra está no código;
- uma tabela e os seus relacionamentos;
- o que o sistema não faz e por quê.

Tempo estimado da demonstração completa: 35 a 40 minutos. Se o tempo for curto, priorize 2.1, 2.3, 2.4 e 2.6.

---

## 1. Preparação (na véspera)

1. Confira que o Python do projeto abre: `.venv\Scripts\python -c "import sqlalchemy"`. Se o Windows bloquear o arquivo do SQLAlchemy, libere em Segurança do Windows › Controle de aplicativos antes do dia.
2. Inicie o XAMPP (MySQL) e confira o `.env` local.
3. Use um banco limpo, para as planilhas de teste não esbarrarem em vendas já cadastradas (RN06):
   - crie `teste_hibrix` de novo no phpMyAdmin (utf8mb4_unicode_ci);
   - rode `python -m scripts.criar_banco`. Ele cria as tabelas, as 16 permissões, os 3 perfis, os fornecedores e o Desenvolvedor.
4. Gere as planilhas com a data do dia: `python -m scripts.gerar_planilhas_teste`. São quatro: `vendas-teste-1`, `-2`, `-invalida` e `-aviso` (ver [modelos/LEIAME.md](modelos/LEIAME.md)).
5. Suba o sistema: `python -m uvicorn app.main:app --reload`. O CSS e o JS são carregados com `?v=` da versão (`VERSAO` em `app/config.py`), então um F5 normal já pega os arquivos atuais.
   - Se você **não** recriou o banco no passo 3, rode antes `sql/migracao_baixa_loja.sql` no `teste_hibrix` (coluna `vendas.baixa_loja_em`). O `criar_banco` só cria tabelas novas; ele não altera as que já existem.
6. Logado como Desenvolvedor, prepare:
   - **Usuários:** um Administrador (`admin2@teste.com`) e um Vendedor (`vendedor@teste.com`). Use senhas com 1 caractere especial (RN48).
   - **Conta do ML:** `CONTA TESTE`, número `123456789`.
   - **Produtos:** os da tabela de [modelos/LEIAME.md](modelos/LEIAME.md) (FT4042 com 3 peças, FT5100 com 1 e FT6200 com 0), mais **FT7000** "Kit de demonstração" com **1 peça**, para mostrar a devolução.
7. **Não importe as planilhas ainda.** A importação é parte da demonstração.
8. Deixe abertos o VS Code (com o projeto), o phpMyAdmin e o Miro.

---

## 2. Demonstração, na ordem das jornadas

Em cada passo: o que fazer, o que deve aparecer e a regra que comprova.

### 2.1 Login, autocadastro e segurança (T01, T07)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Entrar como Vendedor | Vai direto para a tela Estoque (tela inicial do perfil) | RN47 |
| Vendedor digita `/vendas` ou `/administracao` na barra de endereço | 403 "Acesso não permitido para o seu perfil" e registro no log | RN24 |
| Vendedor no Estoque | Não vê custos nem valor; peça reservada aparece como "Indisponível" | RN27, RN38 |
| Errar a senha 5 vezes com o mesmo e-mail | Login bloqueado por 15 min, com mensagem genérica | RN49 |
| Mostrar a senha no banco (`usuarios.senha_hash`) | Só o hash PBKDF2, nunca a senha | RN40 |
| No login, "Solicitar cadastro" com senha sem caractere especial | Erro no campo; a senha não volta para a página | RN48 |
| Solicitar cadastro válido (`novo@teste.com`) | "Pedido recebido. Se este e-mail ainda não tiver cadastro…" | RN56 |
| Tentar entrar com esse usuário | "Seu cadastro ainda está aguardando aprovação." | RN56 |
| Solicitar cadastro de novo com o mesmo e-mail | A **mesma** mensagem, e nada é criado (a tela não revela quais e-mails existem) | RN56, RN49 |
| Administrador abre Usuários › Cadastros pendentes | Só oferece perfis de nível abaixo do dele (Vendedor). Aprova → o usuário entra | RN43, RN56 |

> Depois do bloqueio, use outro e-mail para continuar. O bloqueio é por e-mail.
> O limite de 3 pedidos de cadastro por IP em 1 hora vale para o seu computador: faça no máximo 3 pedidos na demonstração.

### 2.2 Cadastros e entrada de peças (T06, T05)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Cadastrar produto com código `ft - 9000` | Salva como `FT9000` | RN02 |
| Cadastrar outro produto com código do fabricante igual ao código interno de um existente (ex.: `FT4042`) | Erro no campo | RN03 |
| Custo `0` ou vazio | Erro no campo | RN05 |
| Código terminando em X | Sugere marcar "sob encomenda" | RN39 |
| Excluir um produto com peças | Não deixa excluir, só inativar | RN04 |
| Dar entrada de 2 peças no FT9000 | Aparecem no Estoque como Disponíveis, com o custo padrão; a lista da entrada passa a mostrar "(2 disponíveis)" | RF04 |
| Dar entrada de mais 1 peça no FT9000 | **Não grava**: pergunta "FT9000 já tem 2 unidades disponíveis. Confirmar entrada de mais 1?" | RN54 |
| Clicar em "Confirmar entrada" | Grava a 3ª peça | RN54 |
| Abrir o Detalhe dessa 3ª peça (T05) › "Estornar entrada", com motivo | A peça sai do estoque e do valor; log `peca_estornada` com id, produto, custo e motivo | RN55 |
| Tentar estornar uma peça que já foi Avariada, vendida ou devolvida | O cartão "Estornar entrada" não aparece; se forçar o POST, o backend recusa e diz o motivo | RN55 |

### 2.3 Jornada J1: preparar a coleta (T03 → T02)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Importar `vendas-teste-invalida.xlsx` | Planilha rejeitada inteira, diz qual coluna falta (SKU), nada gravado | RN21, RN22 |
| Importar sem escolher a conta | Erro no campo "Conta do ML" | RN31 |
| Importar `vendas-teste-1.xlsx` | 7 importadas, 3 ignoradas; reserva 3 interno e 3 drop | RN06–RN10 |
| Abrir "Ver linhas" no histórico | Motivos: Full, cancelada nunca cadastrada, sem SKU | RF15, RN21 |
| Abrir Envios (T02) | Seções **Hoje** e **Amanhã**, cada venda numa só. Hoje: …005 (perdeu a coleta, data limite = hoje). Amanhã › Interno: …001, …002 (SKU `BK - 1020` achou o FT4042). Amanhã › Drop: …003 (2 unidades, 1 peça, não divide), …004 (SKU sem cadastro), …007 | RN07, RN10, RN12 |
| Bloco Próximos dias | …006 prevista como interno, sem reserva | RN34, RN35 |
| Importar `vendas-teste-2.xlsx` | 1 nova, 1 cancelada; …002 não duplica; a peça da …001 volta a Disponível; a …006 passa para drop na previsão | RN06, RN09, RN14 |
| Importar `vendas-teste-aviso.xlsx` | 5 importadas e um **alerta amarelo** para exportar o relatório de novo; o aviso fica no histórico. Datas limite: NF-e → próximo dia de coleta; Pronto para coleta, Etiqueta impressa, Etiqueta pronta e Envio reagendado → hoje | RN21, RN12 |
| Importar a mesma `vendas-teste-aviso.xlsx` de novo | 0 novas: reimportar não duplica | RN06 |
| Abrir uma planilha no Excel, apagar o texto "N.º de venda" da linha do cabeçalho e importar | Rejeitada: "não encontrei a linha do cabeçalho" | RN21 |
| Venda manual com data limite antes da data da venda | Erro no campo | RN11 |
| Venda manual com data da venda e data limite de **ontem** | Aparece em **Hoje** com a etiqueta "Atrasada", em destaque | RN12 |
| Venda manual com pedido já cadastrado | "Este pedido já está cadastrado" | RN06 |
| Marcar uma venda interna como Enviada sem passar por Separada | Não existe o botão. Se forçar o POST, o backend recusa | RN13 |
| Cancelar uma venda Enviada | Recusado | RN14 |

> A planilha `vendas-teste-aviso.xlsx` usa os mesmos produtos; as reservas dela dependem das peças que sobraram das planilhas anteriores. Por isso ela é importada depois da `vendas-teste-2`.

### 2.4 Envios: avançar várias vendas de uma vez (T02)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Marcar "selecionar todas" no Interno de Amanhã | Só aquela tabela é marcada; a barra mostra "N vendas selecionadas" | RF11 |
| Marcar só uma venda de um pacote | Aviso (sem bloquear): vendas do mesmo pacote saem na mesma caixa | — |
| "Avançar para a próxima etapa" com vendas internas e drop marcadas | Interno Pendente → Separada; Drop Pendente → Pedida ao fornecedor. Cada uma anda **uma** etapa | RN13 |
| Abrir a T02 em duas abas; avançar uma venda numa aba e depois pela outra | Na 2ª aba: "o status mudou para Separada enquanto a tela estava aberta"; as outras marcadas avançam | RN13, RN22 |
| Marcar uma venda Separada e avançar | Vira Enviada e a peça alocada vira "enviada" (sai do estoque) | RN13, RN20 |
| Mostrar no phpMyAdmin | Um log `venda_status` por venda avançada | RN53 |
| Vendedor (sem "alterar status") | Não vê caixas nem barra; se forçar o POST, 403 + log | RN24 |

> Não existe cancelamento em massa, de propósito: cancelar libera peças e continua sendo uma decisão venda por venda (RN14).

### 2.4.1 Canceladas: dar baixa no sistema da loja (T02)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Cancelar uma venda Pendente na T02 (botão Cancelar da linha) | As peças voltam a Disponível e a venda aparece em **"Canceladas: dar baixa no sistema da loja"**, com a data e a hora de agora | RN14, RN57 |
| Mostrar que a venda …001 (cancelada pela `vendas-teste-2.xlsx`) também está lá | Cancelamento pela planilha entra na mesma lista | RN57 |
| Clicar em "Baixa feita" e confirmar | Mensagem verde; a venda some da seção; volta para o mesmo dia | RF22, RN57 |
| Clicar de novo pela outra aba (antes de recarregar) | Aviso amigável "já estava com a baixa registrada em …", sem erro e sem 2º log | RN57 |
| Mostrar no phpMyAdmin `SELECT id, pedido_ml, status, baixa_loja_em FROM vendas WHERE status = 'cancelada';` | `baixa_loja_em` preenchida só na que teve baixa; o status continua "cancelada" | RN57 |
| Log `venda_baixa_loja` | Pedido, quem e quando, gravado na mesma transação da baixa | RN53 |
| Perfil sem "alterar status" (que veja os envios) | Vê a lista, sem o botão; se forçar o POST, 403 + log | RN24 |

> Só aparecem as canceladas dos últimos 15 dias, para as antigas não lotarem a lista. Para mostrar isso, cite a regra e a consulta em `venda_service.canceladas_aguardando_baixa` (seção 3).

### 2.5 Venda de balcão (T04)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Antes: Administrador dá entrada de 1 peça de FT5100 (T06) | Na T02, a …006 volta a ser prevista como interno, com essa peça nova | RN34 |
| Vendedor vende essa peça Disponível do FT5100 no balcão | Venda Concluída; a peça sai do estoque e do valor | RN25, RN26 |
| Administrador vê o aviso de que a previsão da …006 passou para drop; o Vendedor não vê | Aviso só com "ver previsões", e fica no log | RN37, RN38 |
| Tentar vender uma peça Reservada | "indisponível", sem dizer o motivo | RN25, RN38 |
| Vendedor tenta cancelar a venda de balcão | Sem o botão; a rota responde 403 | RN28 |
| Administrador cancela | A peça volta a Disponível | RN28 |

### 2.6 Jornada J2: devolução e segundo retorno (T04, T05)
Use o FT7000 (1 peça só, então é sempre a mesma unidade):
1. Venda manual de FT7000 com data limite no próximo dia útil → Interno → Separada → Enviada.
2. Registrar devolução pelo número do pedido, condição **Apta** → a peça volta a Disponível com 1 retorno (RN17).
3. Outra venda manual de FT7000 → a mesma peça é reservada → Separada → Enviada.
4. Nova devolução → a peça fica **Bloqueada** e aparece o alerta de possível dano ou incompatibilidade (RN18).
5. Detalhe da peça (T05): linha do tempo com as 2 vendas e as 2 devoluções (RF13). Liberar com justificativa (RF12).

Casos inválidos:
- devolução de venda que não está Enviada → recusada (RN16);
- condição Avariada sem descrição → erro no campo (RN16).

### 2.7 Estoque e valor do estoque (T04)
- Resumo por fornecedor e total, com avariadas e bloqueadas à parte (RN20).
- Mostre que a peça enviada não conta e que a vendida no balcão também não.
- Coluna **"Disponíveis do produto"**: cada linha continua sendo uma unidade (o ID é usado nas devoluções), e o número repete o total de peças Disponíveis daquele produto. Ordene clicando no título.
- Filtro **Fornecedor**: vale para a lista e para o valor do estoque ("Mostrando só o fornecedor…"). Clique no nome de um fornecedor na tabela de valores para aplicar o mesmo filtro; "Ver todos os fornecedores" volta.
- Entre como Vendedor: o filtro funciona na lista, mas o cartão de valor não aparece (RN27).

### 2.8 Perfis e usuários (T07)
| Ação | Resultado esperado | Regra |
|---|---|---|
| Administrador tenta editar o Desenvolvedor ou criar perfil de nível 1 ou 2 | Recusado | RN42, RN43 |
| Administrador tenta mudar o próprio perfil | Recusado | RN44 |
| Inativar o perfil Vendedor com usuário ativo | Recusado | RN46 |
| Inativar o usuário Vendedor e tentar entrar com ele | Login recusado | RN29 |
| Recusar um cadastro pendente | O usuário fica inativo (não é apagado) e aparece como "Recusado" | RN56 |

### 2.9 Log (sem tela, de propósito: fora do escopo)
No phpMyAdmin:
```sql
SELECT data_hora, tipo, nivel, acao, detalhes, ip
FROM logs ORDER BY id DESC LIMIT 30;
```
O que mostrar:
- aparecem os acessos negados, o bloqueio, a importação, o cancelamento, a venda de balcão, o estorno (`peca_estornada`), os pedidos de cadastro, os avanços de status e as baixas no sistema da loja (`venda_baixa_loja`) (RN51);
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
| T02 separada em Hoje / Amanhã | `venda_service.lista_de_envios` (só exibição; a reserva continua em `reservar_para_coleta`) |
| RN13 status sem pular | `venda_service.PROXIMO_STATUS`, `avancar_status` (com `status_visto`) |
| RF11 avanço em massa | rota `app/routes/envios.py` → `avancar_em_massa`; `app/validations/vendas.py` → `validar_selecao_em_massa`; `venda_service.avancar_em_massa` |
| RN14 cancelar e liberar peças | `venda_service.cancelar_na_sessao` |
| RN16–RN18 devolução e bloqueio | `app/services/devolucao_service.py` → `registrar_devolucao` (`RETORNOS_PARA_BLOQUEAR = 2`) |
| RN20 valor do estoque (e filtro de fornecedor) | `app/services/estoque_service.py` → `resumo_do_valor(fornecedor_id)` |
| Disponíveis do produto (T04 e T06) | `app/services/produto_service.py` → `pecas_disponiveis_por_produto` (um GROUP BY) |
| RN21 planilha | `app/services/planilha_vendas_ml.py` → `achar_linhas_do_relatorio` (data, cabeçalho e aviso), `mapear_colunas` (colunas pelo nome, 1ª ocorrência), `interpretar_situacao` (data limite) |
| RN22/RN53 transação + log | `app/database.py` → `transacao`; `app/services/log_service.py` → `registrar_log` |
| RN24 permissão em toda rota | `app/dependencias.py` → `exigir_permissao`, `negar_acesso` |
| RN25–RN28, RN37 balcão | `app/services/balcao_service.py` |
| RN40 hash da senha | `app/security.py` → `gerar_hash_senha`, `verificar_senha` |
| RN43/RN44 níveis | `app/dependencias.py` → `nivel_abaixo`; `perfil_service` e `usuario_service` → `conferir_pode_gerenciar` |
| RN48 senha | `app/validations/usuario.py` → `senha_valida` |
| RN49 bloqueio de login | `app/services/auth_service.py` → `email_bloqueado` (`MAX_TENTATIVAS`, `JANELA_TENTATIVAS`) |
| RN54 confirmação na entrada | `estoque_service.dar_entrada` (campo `confirmar`) |
| RN55 estorno de peça | `estoque_service.motivo_para_nao_estornar`, `estornar_peca`; rota `/estoque/pecas/{id}/estornar` |
| RN56 autocadastro | `app/services/cadastro_service.py` → `solicitar_cadastro`, `passou_do_limite`, `registrar_falha`; `usuario_service.aprovar_cadastro`, `recusar_cadastro` |
| RN57 canceladas sem baixa | `venda_service.canceladas_aguardando_baixa` (`DIAS_PARA_BAIXA = 15`, data do log `venda_cancelada`), `registrar_baixa_loja`; rota `/envios/baixa-loja/{id}`; coluna `vendas.baixa_loja_em` (`sql/migracao_baixa_loja.sql`) |
| Versão contra o cache do navegador | `app/config.py` → `VERSAO`; `app/jinja.py` (global); `templates/base.html` (`?v={{ VERSAO }}`) |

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
- perfil N–N permissões;
- usuário → perfil (vazio enquanto o autocadastro aguarda aprovação).

---

## 4. Perguntas prováveis

- **Por que a sincronização com a API (RF06) não está pronta?** O ML ainda não liberou a criação da aplicação no painel de desenvolvedor, e isso não depende de mim. A importação da planilha (RF07) entrega o mesmo resultado: as vendas entram, não duplicam e os cancelamentos são atualizados.
- **Por que a previsão não é gravada?** Uma venda futura ainda pode ser cancelada pelo comprador. Se a peça ficasse presa, não poderia ser vendida no balcão (RN34).
- **Por que uma venda de 2 unidades não é dividida?** Mandar parte do estoque e parte do fornecedor viraria dois envios para o mesmo pedido (RN10, fora do escopo).
- **Por que a hora vem do Python e não do MySQL?** A AlwaysData roda em UTC. `app/datas.py` deixa tudo no horário de Brasília, e o bloqueio de login compara horas do mesmo relógio.
- **O que acontece se a importação der erro no meio?** `transacao()` desfaz tudo (RN22).
- **Como o Desenvolvedor recupera a senha?** Pelo terminal, com `python -m scripts.redefinir_senha`, porque pela tela ninguém tem nível acima dele (RN42).
- **Onde ficam as senhas do banco e as chaves?** No `.env`, fora do Git. O `.env.example` não tem valores reais (RN41).
- **Por que as colunas da planilha são achadas pelo nome?** O ML gera colunas diferentes dependendo da conta (na Conta 01 falta "Depósito" e aparece outra depois de "SKU"). Com posição fixa, o arquivo era rejeitado.
- **E os nomes repetidos ("Estado" duas vezes)?** Vale sempre a primeira ocorrência. O segundo "Estado" é a UF do endereço do comprador e nunca é lido (RN52).
- **Por que a planilha com o aviso do ML é importada mesmo assim?** O que veio é válido. A tela avisa para exportar de novo, e reimportar não duplica (RN06).
- **Por que "Informe a NF-e já emitida" vai para o próximo dia de coleta?** Foi decisão minha: é só uma pendência de comunicação com o 2ERP, e são encomendas do dia seguinte.
- **Por que estornar exclui a peça em vez de marcar como Avariada?** A avariada continua no estoque e no valor de Avarias, e a peça nunca existiu. Só peças sem nenhuma história podem ser estornadas, e o log guarda tudo (RN55). Assim não foi preciso mudar o banco.
- **O estorno confere tudo?** Quase. Uma reserva de venda do ML que foi cancelada não deixa o número da peça em lugar nenhum, então esse caso não pode ser conferido. Está escrito como limite na RN55.
- **Por que o autocadastro responde igual para e-mail novo e repetido?** Para a tela pública não servir para descobrir quais e-mails têm conta, o mesmo motivo da mensagem genérica do login (RN49, RN56).
- **No avanço em massa, por que a tela manda o status junto com o id?** Se outra pessoa já tivesse avançado a venda, ela andaria de novo e pularia uma etapa na prática. O backend recusa a venda que mudou (RN13).
- **Por que cada venda do avanço em massa tem a sua transação?** Uma venda que não pode avançar não desfaz as outras (resultado parcial), e cada avanço tem o seu log (RN22, RN53).
- **A separação Hoje/Amanhã mudou a reserva?** Não. É só exibição; a reserva continua valendo para tudo até o dia da coleta (RN35).
- **Por que a data do cancelamento vem do log e não do `atualizado_em`?** O `atualizado_em` é preenchido pelo relógio do MySQL, que na AlwaysData está em UTC (3 horas à frente), e muda em qualquer alteração da venda. O log é gravado pelo Python com a hora de Brasília, e todo cancelamento (botão ou planilha) passa por `cancelar_na_sessao`, que grava esse log.
- **Por que só os últimos 15 dias?** Já existiam canceladas antigas no banco, e elas lotariam a lista. A baixa no 2ERP é feita nos dias seguintes ao cancelamento.
- **Por que uma coluna nova e não um status novo?** A venda continua cancelada: a baixa é só um controle da loja. Um status novo mudaria a sequência da RN13 e todas as consultas que usam "cancelada".
- **Como a coluna foi criada no banco que já existia?** Por um script de migração (`sql/migracao_baixa_loja.sql`), com backup, ALTER TABLE, conferência e como desfazer, porque o `create_all` só cria tabelas novas.
- **Para que serve o `?v=` no endereço do CSS e do JS?** O navegador guarda esses arquivos pelo endereço completo. Com a versão nova o endereço muda e ele baixa o arquivo novo, sem Ctrl+F5. A cada versão nova, atualizo `VERSAO` em `app/config.py`.

---

## 5. O que o sistema não faz nesta versão (e por quê)

| Não faz | Por quê |
|---|---|
| Sincronização pela API do ML (RF06) | O ML não liberou o painel de desenvolvedor; as vendas entram pela planilha (RF07) |
| Sincronização automática e webhooks | Exige tarefa agendada e endpoint público; fica fora do prazo |
| Alterar dados no ML | O sistema só lê |
| Pedido automático ao fornecedor | Fora do escopo aprovado |
| Financeiro e nota fiscal | Já são feitos em outro sistema |
| Tela de logs | Fica para uma versão futura; o log está no banco |
| Cancelamento em massa | De propósito: cancelar libera peças e é decidido venda por venda (RN14) |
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
| **RF21 / RN56: autocadastro com aprovação** de um administrador | Novos usuários pedem o acesso sem o Desenvolvedor criar cada conta; ninguém entra sem perfil |
| Planilha: colunas achadas **pelo nome**, com a 1ª ocorrência dos nomes repetidos | O layout muda entre contas do ML (Conta 01) |
| Planilha: linha da data e do cabeçalho **procuradas**; linha de aviso do ML importa com alerta | O ML às vezes inclui uma linha de aviso e tudo desce uma linha |
| Planilha: envios pelos **Correios** ("Para enviar no dia…") e situações novas (NF-e, Pronto para coleta, Etiqueta impressa/pronta, Envio reagendado) | Relatórios reais tinham vendas pendentes que sumiam por "situação não reconhecida" |
| **RN54: confirmação na entrada** quando o produto já tem peças | Uma entrada foi lançada duas vezes por engano |
| **RN55: estorno de peça** lançada por engano | Corrigir as peças que não existem sem distorcer o valor de Avarias |
| T04: coluna "Disponíveis do produto" e filtro de fornecedor também no valor | Os vendedores precisavam ver a quantidade; ver o valor de um fornecedor só |
| T02 separada em **Hoje / Amanhã / Próximos dias** | A lista única misturava atrasadas, de hoje e de amanhã |
| RF11: **avanço de várias vendas de uma vez** | Agilizar a separação e o envio; cada venda anda só uma etapa |
| **RF22 / RN57: canceladas para dar baixa no sistema da loja**, com a coluna nova `vendas.baixa_loja_em` | A loja precisa dar baixa no 2ERP de cada pedido cancelado e não tinha como saber quais já tinham sido baixados |

> Essas mudanças estão no `docs/PLANEJAMENTO.md`. Confira antes da homologação se também estão no Miro.
