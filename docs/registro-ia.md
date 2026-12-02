# Registro do uso de IA — Hibrix

Registro exigido pela UC3: o que foi pedido à IA, o que ela sugeriu, o que o aluno decidiu e como testou.

### 2026-11-13 — Nome do sistema
- **Necessidade:** escolher um nome comercializável, sem prender o sistema ao Mercado Livre.
- **Uso da IA:** pedi sugestões de nomes ligados a estoque híbrido, devoluções e fluxo.
- **Sugestão recebida:** listas com Rebote, Origo, Fluxa, Hibra, Hibrix e outros.
- **Decisão do aluno:** escolhi Hibrix. Descartei Origo (empresas de software com o mesmo nome) e Hibra (domínio já registrado).
- **Teste:** conferi hibrix.com.br no registro.br (disponível) e a marca no INPI (nada encontrado).

### 2026-11-13 — Estrutura inicial do projeto
- **Necessidade:** organizar as pastas do projeto em FastAPI.
- **Uso da IA:** pedi a estrutura inicial seguindo as diretrizes do curso.
- **Sugestão recebida:** pastas app/routes, services, validations, templates, static, docs; senhas com PBKDF2-SHA512; acesso ao banco com SQL escrito à mão (PyMySQL).
- **Decisão do aluno:**
- **Teste:**

### 2026-11-26 — Banco de dados com SQLAlchemy
- **Necessidade:** criar as 13 tabelas aprovadas no Miro.
- **Uso da IA:** pedi os models e o script de criação do banco.
- **Sugestão recebida:** models em SQLAlchemy com PK, FK, únicos e CHECKs; script que cria tabelas, permissões, perfis, fornecedores e o usuário Desenvolvedor; remoção da coluna senha_salt (o salt já vai dentro de senha_hash).
- **Decisão do aluno:** troquei o SQL escrito à mão pelo SQLAlchemy, como aprendi no curso. (completar: aceitou a remoção do senha_salt?)
- **Teste:**

---

## Etapa 2 — Desenvolvimento e correções (29/11 a 02/12)

> Nas entradas abaixo, o texto entre parênteses na "Decisão do aluno" e no "Teste" é para completar ou conferir.
> Os testes automáticos citados foram feitos pela IA com **dados inventados**, no banco local `teste_hibrix`; nenhuma planilha real foi versionada.

### 2026-11-29 — Autocadastro com aprovação (RF21, RN56)
- **Necessidade:** novos usuários (vendedores) precisavam pedir o próprio acesso sem o Desenvolvedor criar cada conta, e sem ninguém entrar antes de ser aprovado.
- **Uso da IA:** pedi ao Claude Code uma tela pública de cadastro com aprovação por um administrador.
- **Sugestão recebida:** usuário criado ativo e sem perfil (perfil_id NULL, com script `sql/migracao_autocadastro.sql`, porque o create_all não altera tabela existente); sem perfil não entra; o administrador aprova escolhendo um perfil de nível abaixo do seu (RN43) ou recusa (fica inativo, não é apagado); e-mail repetido recebe a mesma resposta de um cadastro novo, para a tela não revelar quais e-mails existem; limite de 3 pedidos por IP em 1 hora, com log "cadastro_limite"; senha com a mesma regra e o mesmo hash dos outros usuários (RN48, RN40). Também apontou que os logs na AlwaysData mostravam o IP `::1` e sugeriu `--forwarded-allow-ips "::1"` no comando do uvicorn.
- **Decisão do aluno:** escolhi deixar o perfil vazio (em vez de um perfil "Pendente") e a mesma mensagem para e-mail repetido, com o caso registrado no log; aceitei o log do limite por IP. (confira)
- **Teste:** 47 verificações com dados inventados: senha fraca e confirmação diferente recusadas, cadastro válido, login do pendente, e-mail repetido sem criar nada, limite por IP, aprovação pelo Administrador só como Vendedor, aprovação pelo Desenvolvedor como Administrador, recusa, reativação e 403 sem a permissão. (complete com o seu teste na tela)

### 2026-11-29 — Nova paleta de cores, logo e favicon
- **Necessidade:** dar identidade visual ao Hibrix (preto, cinza e amarelo) com logo e ícone da aba.
- **Uso da IA:** **a logo e o favicon foram criados com ajuda de IA**; depois pedi ao Claude Code para aplicar a paleta e a logo, mudando só CSS e templates (sem rotas, regras, banco ou JavaScript novo).
- **Sugestão recebida:** cores só em variáveis no `:root`; botão principal amarelo com texto preto (branco sobre amarelo não se lê); barra preta na aba ativa (amarelo sobre branco quase não aparece); foco com dois anéis (amarelo e preto) para aparecer no fundo claro e no topo preto; macro `partes/logo.html`; fonte Montserrat 800 carregada só com as letras de "hibri". Avisou que o Google Fonts é uma requisição externa.
- **Decisão do aluno:** (complete: aceitou as decisões de contraste? manteve o Google Fonts?)
- **Teste:** contraste calculado pela fórmula do WCAG (texto 18,7:1; preto sobre o amarelo 14,8:1; nenhum texto abaixo de 4,5:1) e prints de todas as telas no computador e no celular (390px). (complete com a sua conferência)

### 2026-11-29 — Planilha do ML: colunas achadas pelo nome (Conta 01)
- **Necessidade:** a planilha de vendas da "CS Peças (Conta 01)" era rejeitada ("coluna obrigatória não encontrada"), porque o sistema lia as colunas por posição fixa e o ML gera colunas diferentes dependendo da conta.
- **Uso da IA:** descrevi a causa que eu já tinha investigado e pedi a leitura pelo nome das colunas.
- **Sugestão recebida:** montar um mapa nome → coluna na linha do cabeçalho, sem diferença de maiúsculas e espaços; em nomes repetidos, usar a PRIMEIRA ocorrência (o segundo "Estado" é a UF do comprador e nunca é lido, RN52); manter a RN21 listando os nomes que faltam, sem letra de coluna.
- **Decisão do aluno:** (complete)
- **Teste:** 33 verificações com planilhas inventadas nos dois layouts (antigo e Conta 01), em .xlsx e CSV com ";" e ",", com "Estado" repetido e sem a coluna SKU; o relatório real foi conferido só pelas contagens, sem expor dados. (complete com a importação na tela)

### 2026-11-29 — Planilha do ML: envios pelos Correios
- **Necessidade:** mesmo com as colunas certas, a Conta 01 não importava nenhuma venda: ela envia pelos Correios e o ML escreve "Para enviar no dia 9 de dezembro" e "Para enviar amanhã", textos que o sistema não reconhecia.
- **Uso da IA:** pedi para investigar por que a planilha ainda não funcionava.
- **Sugestão recebida:** reconhecer "Para enviar no dia X", "Para enviar amanhã" e "Para enviar hoje" do mesmo jeito que os textos da coleta; manter Entregue, A caminho e Devolvido ignoradas; a IA perguntou antes de mudar, porque é uma regra de interpretação.
- **Decisão do aluno:** decidi importar as vendas pendentes de qualquer data, não só as do próximo dia. (confira)
- **Teste:** a planilha da Conta 01 passou de 0 para 10 vendas a importar, todas válidas; a da outra conta continuou igual; 33 verificações anteriores continuaram passando.

### 2026-12-01 — Autocadastro: erro do banco escondido e mensagem enganosa
- **Necessidade:** com a migração do autocadastro não aplicada, o INSERT falhava (MySQL 1048), o `except IntegrityError: pass` escondia o erro e a tela dizia "Cadastro enviado" sem gravar nada.
- **Uso da IA:** pedi ao Claude Code para ignorar só o e-mail duplicado e registrar os outros erros, mantendo a proteção contra descoberta de e-mails.
- **Sugestão recebida:** conferir o código do MySQL (`erro.orig.args[0]`): 1062 (duplicado) mantém a resposta de sucesso; os outros gravam o log "cadastro_erro" (segurança, crítico, numa transação nova) e mostram uma mensagem de erro genérica (HTTP 500). Mensagem de envio reescrita para servir aos dois casos.
- **Decisão do aluno:** (complete)
- **Teste:** 11 verificações: cadastro novo, e-mail repetido, limite por IP e o erro do banco simulado (1048 → 500, nada gravado, log sem senha nem hash). (complete com o seu teste na tela)

### 2026-12-01 — Ambiente de testes: bloqueio do Windows
- **Necessidade:** os testes com o banco não rodavam: o Windows (Controle de Aplicativo) bloqueou os arquivos compilados do SQLAlchemy 2.1.9 na .venv do projeto.
- **Uso da IA:** pedi para a IA rodar os testes ela mesma.
- **Sugestão recebida:** a IA não tentou contornar a proteção do Windows por conta própria; ofereceu duas opções: eu liberar o arquivo no Windows, ou criar uma venv temporária, fora do projeto, com o SQLAlchemy usando a versão em Python puro (sem os arquivos compilados). Também identificou que o MySQL do XAMPP estava desligado.
- **Decisão do aluno:** escolhi a venv temporária, sem mexer na .venv nem no projeto. (confira; e anote se liberou o arquivo depois)
- **Teste:** com a venv temporária, os testes dos itens rodaram de ponta a ponta no `teste_hibrix`.

### 2026-12-01 — Planilha do ML: linha de aviso e situações não reconhecidas
- **Necessidade:** relatórios com a linha "Não foi possível exibir alguns dados" eram rejeitados (a data e o cabeçalho desciam uma linha); vendas com NF-e pendente, etiqueta ou envio reagendado caíam em "situação não reconhecida" e sumiam dos envios.
- **Uso da IA:** pedi para procurar as linhas da data e do cabeçalho em vez de usar posições fixas e para incluir as situações novas.
- **Sugestão recebida:** função `achar_linhas_do_relatorio` (procura nas 15 primeiras linhas); importar com alerta quando houver o aviso, que também fica no histórico; situações novas conferidas pelo Estado logo depois de cancelada e Full; gerador de teste ajustado para usar a data no Estado, como no relatório real, e a planilha nova `vendas-teste-aviso.xlsx`.
- **Decisão do aluno:** defini que "Informe a NF-e já emitida" vai para o próximo dia de coleta (é só a comunicação com o 2ERP; são encomendas do dia seguinte) e que as outras situações saem no dia do relatório. (confira)
- **Teste:** 26 verificações do leitor e 14 de ponta a ponta pela rota (alerta na tela, datas limite gravadas, reimportação sem duplicar, planilha sem "N.º de venda" rejeitada). (complete com a importação na tela)

### 2026-12-01 — Quantidade disponível na tela de Estoque
- **Necessidade:** os vendedores usam a T04, que lista uma linha por peça, mas não viam quantas unidades disponíveis o produto tem.
- **Uso da IA:** pedi para adicionar a quantidade sem agrupar as linhas (o ID de cada peça é usado nas devoluções).
- **Sugestão recebida:** reaproveitar `produto_service.pecas_disponiveis_por_produto` (a mesma consulta GROUP BY da coluna "Em estoque" de Produtos) e mostrar o total numa coluna nova, ordenável, visível para todos os perfis (não envolve custo).
- **Decisão do aluno:** (complete)
- **Teste:** 13 verificações: produto com 2 disponíveis e 1 avariada mostra 2 em todas as linhas; produto só com avariada mostra 0; uma única consulta GROUP BY; conferido como Desenvolvedor e como Vendedor.

### 2026-12-01 — Entradas duplicadas: confirmação e estorno (RN54, RN55)
- **Necessidade:** o mesmo produto recebeu entrada duas vezes por engano; ficaram 4 peças que não existem (16, 18, 20 e 23). Não havia como desfazer: marcar como Avariada distorceria o valor de Avarias.
- **Uso da IA:** pedi uma confirmação na entrada e uma forma correta de estornar, sugerindo excluir só peça sem história.
- **Sugestão recebida:** (a) mostrar as unidades disponíveis na entrada e exigir `confirmar=sim` no backend quando já houver alguma, com a confirmação valendo só para aquela entrada; (b) excluir a peça só se estiver Disponível e sem nenhuma história (alocação, devolução, mudança de condição, venda de balcão), com motivo, permissão gerenciar_produtos e log "peca_estornada" na mesma transação. Apontou um limite: a reserva do ML cancelada não deixa rastro da peça.
- **Decisão do aluno:** escolhi excluir em vez de criar um status novo, para não mudar o banco. (confira; e anote o estorno das peças 16, 18, 20 e 23 na AlwaysData)
- **Teste:** 21 verificações: entrada direta sem disponíveis, pergunta com 2 disponíveis, "confirmar=nao" não grava, estorno com motivo e log, valor do estoque caindo, estorno recusado em peça avariada, que voltou de avariada ou vendida no balcão, e 403 para o Vendedor.

### 2026-12-01 — Fornecedor no valor do estoque
- **Necessidade:** o cartão de valor da T04 mostrava só o total geral e todos os fornecedores; eu queria ver o valor e as unidades de um fornecedor só.
- **Uso da IA:** pedi para reaproveitar o filtro "Fornecedor" da lista de peças também no cartão de valor.
- **Sugestão recebida:** `resumo_do_valor` recebe o fornecedor e filtra na mesma consulta (GROUP BY); um seletor só para a tela; nome do fornecedor na tabela vira link do filtro; aviso "Mostrando só..." com "Ver todos". O valor continua só para quem tem ver_custos (RN27).
- **Decisão do aluno:** (complete)
- **Teste:** 15 verificações: fornecedor X = R$ 30,00 em 2 unidades e avarias de R$ 5,00; Y = R$ 7,00 com peça reservada; fornecedor inválido vira "Todos"; Vendedor sem o cartão.

### 2026-12-01 — Filtros desalinhados e contorno de foco no clique
- **Necessidade:** na T04 o texto de ajuda do Fornecedor desalinhava os outros filtros; ao clicar no título de uma seção retrátil aparecia o contorno de foco.
- **Uso da IA:** pedi para corrigir na classe compartilhada de filtros e trocar :focus por :focus-visible.
- **Sugestão recebida:** (a) alinhar `.filtros` pelo topo, com alturas fixas para rótulo, caixas e botão; (b) a IA mostrou, testando no navegador, que o CSS já usava :focus-visible e que o contorno aparecia quando, depois do clique, se apertava uma tecla; a solução foi o título soltar o foco depois de um clique de MOUSE, mantendo o contorno para quem usa o teclado.
- **Decisão do aluno:** (complete)
- **Teste:** 15 verificações no Edge, em 1280px e 390px, nas 5 telas com filtros; clique + seta sem contorno; Tab + Enter com contorno.

### 2026-12-01 — Envios separados por dia
- **Necessidade:** a T02 misturava numa lista só as vendas atrasadas, de hoje e de amanhã, o que confundia na hora de separar.
- **Uso da IA:** pedi para separar em Hoje (com atrasadas), Amanhã e Próximos dias, sem mudar a reserva.
- **Sugestão recebida:** separar por dia no service (data limite até hoje → Hoje; depois de hoje até o dia da coleta → Amanhã), cada dia com Interno, Drop e A definir; macro `blocos_do_dia` reaproveitando `tabela()` e `linha()`; botão de reserva e aviso de drops uma vez só no topo, porque a reserva vale para a coleta inteira; volumes no topo (total) e por dia.
- **Decisão do aluno:** (complete)
- **Teste:** 16 verificações com vendas inventadas atrasadas, de hoje, de amanhã e de depois da coleta; data trocada para feriado; reserva cruzando Hoje e Amanhã.

### 2026-12-01 — Edição em massa na tela de Envios
- **Necessidade:** avançar várias vendas de uma vez na T02, em vez de clicar venda por venda.
- **Uso da IA:** pedi caixas de seleção por tabela, um botão "Avançar para a próxima etapa" e resultado parcial, sem cancelamento em massa.
- **Sugestão recebida:** reaproveitar `avancar_status` (RN13) com duas opções novas: "próximo da sequência" e o status que a tela mostrava, para recusar a venda que mudou enquanto a tela estava aberta (senão ela pularia uma etapa); cada venda na sua transação com o seu log; validação dos ids e limite de 200 no backend; JavaScript só para a seleção, o contador e o aviso de pacote pela metade.
- **Decisão do aluno:** (complete)
- **Teste:** 24 verificações no backend (interno e drop misturados, venda já enviada, cancelada, com status mudado, entradas inválidas e sem permissão → 403) e 9 no Edge (seleção por tabela, contador, aviso de pacote, barra presa no topo no celular). O print mostrou uma caixa de aviso vazia, que foi corrigida no CSS.

### 2026-12-02 — Versão nos arquivos estáticos (cache do navegador)
- **Necessidade:** depois de uma atualização, o navegador continuou usando o main.js e o style.css antigos; a edição em massa parecia quebrada até apertar Ctrl+F5.
- **Uso da IA:** pedi uma versão no endereço dos arquivos estáticos.
- **Sugestão recebida:** constante `VERSAO` em `app/config.py` (no código, porque muda junto com ele), global do Jinja, e `?v={{ VERSAO }}` no CSS, JS e favicon do base.html; a mesma constante no `FastAPI(version=...)`.
- **Decisão do aluno:** (complete)
- **Teste:** 4 verificações no Edge com o cache ligado: a 2ª página usou o cache; depois de mudar a versão e apertar F5 normal, os arquivos vieram com o ?v= novo, direto do servidor.

### 2026-12-02 — Canceladas: baixa no sistema da loja (RF22, RN57)
- **Necessidade:** quando um pedido do ML é cancelado, preciso dar baixa no 2ERP; o ML deixa o pedido visível por dias e eu não lembrava quais já tinha baixado.
- **Uso da IA:** pedi uma seção na T02 com as canceladas sem baixa e um botão "Baixa feita", com coluna nova e migração.
- **Sugestão recebida:** coluna `vendas.baixa_loja_em` (NULL = falta baixa) e `sql/migracao_baixa_loja.sql` com backup, ALTER, conferência e como desfazer; a data do cancelamento vem do log "venda_cancelada" (hora de Brasília) em vez do `atualizado_em` (relógio do MySQL, UTC na AlwaysData); janela de 15 dias; baixa e log na mesma transação; baixa repetida só avisa.
- **Decisão do aluno:** escolhi a coluna nova e a janela de 15 dias. (confira; complete: aceitou usar a data do log? quantas canceladas apareceram na loja?)
- **Teste:** 22 verificações: cancelada recente aparece, de 20 dias não, baixa some e gera log, baixa repetida avisa, venda não cancelada é recusada, perfil sem permissão → 403; migração testada no banco local. A frase de ajuda que citava o botão para quem não o tinha foi corrigida.

### 2026-12-01 e 2026-12-02 — Documentação: planejamento e roteiro de homologação
- **Necessidade:** refletir no planejamento e no roteiro tudo o que mudou na Etapa 2, como pedem as diretrizes (seção 7).
- **Uso da IA:** pedi para atualizar o `docs/PLANEJAMENTO.md` e o `docs/roteiro-homologacao.md` depois de cada lote.
- **Sugestão recebida:** RF21 e RF22, RN54 a RN57, RF04/RF10/RF11 revistos, telas T01, T02, T04 a T07, validações e erros novos, a leitura da planilha do ML reescrita e uma lista de decisões da Etapa 2; no roteiro, as demonstrações novas, as funções de cada regra, perguntas prováveis e as diferenças em relação ao Miro. A IA também corrigiu um resultado esperado que estava errado no roteiro (a venda "atrasada" da planilha de teste).
- **Decisão do aluno:** (complete: revisou os textos? levou as mudanças para o Miro?)
- **Teste:** conferência das funções citadas no roteiro contra o código atual (todas existem). (complete com o ensaio da homologação)

<!-- Modelo para novas entradas:
### AAAA-MM-DD — <assunto>
- **Necessidade:**
- **Uso da IA:**
- **Sugestão recebida:**
- **Decisão do aluno:**
- **Teste:**
-->
