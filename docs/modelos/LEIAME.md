# Planilhas de teste da importação de vendas (RF07)

Dados **inventados**. Nenhum comprador real: as colunas de nome, CPF e endereço existem
no cabeçalho, igual ao relatório do ML, mas ficam vazias (regra 8 do CLAUDE.md).

## Gerar no dia da demonstração

As datas dependem do dia: a data limite vem do texto "coleta do dia..." e a reserva
usa o próximo dia de coleta a partir de hoje (RN12). Por isso, gere as planilhas no
próprio dia, na pasta raiz do projeto:

```
python -m scripts.gerar_planilhas_teste
```

## Preparar o banco antes de importar

1. **Contas do ML** (Administração): cadastre uma conta, por exemplo `CONTA TESTE`, número `123456789`.
2. **Produtos** (Cadastros):

   | Código interno | Código do fabricante | Nome | Fornecedor | Custo | Peças (botão Entrada) |
   |---|---|---|---|---|---|
   | FT4042 | BK1020 | Bucha da bandeja dianteira | Brucke | 35,00 | 3 |
   | FT5100 | EF5100 | Coxim do motor | EcoFlex | 89,90 | 1 |
   | FT6200 | YM6200 | Batente do amortecedor | Ymax | 22,50 | 0 |

   O produto ZZ9999 **não** é cadastrado. Ele serve para mostrar o SKU sem cadastro.

## 1. `vendas-teste-1.xlsx` — primeira importação

Resultado esperado: **7 importadas, 3 ignoradas**. A reserva fica com **3 interno e
3 drop**, sendo 1 sem cadastro.

| Venda (final) | Caso | Resultado | Regra |
|---|---|---|---|
| …001 | FT4042, coleta no próximo dia útil | Interno | RN08 |
| …002 | SKU `BK - 1020` (código do fabricante, com espaço e hífen) | Interno, achou o FT4042 | RN02, RN07 |
| …003 | FT5100, **2 unidades**, só 1 peça no estoque | Drop inteira, não divide | RN10 |
| …004 | SKU ZZ9999 | Drop, "SKU sem cadastro" | RN07 |
| …005 | "não estava pronto… entregue na próxima coleta" | Atrasada (data limite = hoje), interno | RN09 |
| …006 | FT5100, coleta daqui a alguns dias | Não reserva; aparece na previsão como interno | RN34, RN35 |
| …007 | Pacote de diversos produtos, FT6200 sem peças | Drop (o número fica também como pacote) | RN06 |
| …008 | Venda Full | Ignorada: o ML despacha do centro dele | — |
| …009 | Cancelada e nunca cadastrada | Ignorada | — |
| …010 | Sem SKU | Ignorada, com o motivo no relatório | RN21 |

Onde conferir: **Envios de amanhã** (T02), a lista de **Vendas** e o **Histórico de
importações** ("Ver linhas").

## 2. `vendas-teste-2.xlsx` — o relatório de mais tarde

Resultado esperado: **1 importada, 1 cancelada, 0 ignoradas**.

| Venda (final) | Caso | Resultado | Regra |
|---|---|---|---|
| …001 | Agora cancelada no ML | Cancelada no Hibrix; a peça FT4042 volta a Disponível | RN14 |
| …002 | Igual à primeira planilha | Não duplica (nem aparece no relatório) | RN06 |
| …011 | Venda nova de FT5100 para a próxima coleta | Interno: fica com a única peça | RN09 |

Repare que a venda …006 (FT5100, coleta mais distante) passa a aparecer como **drop**
na previsão. A …011 tem data limite mais próxima e fica com a peça primeiro (RN09).

## 3. `vendas-teste-invalida.xlsx` — planilha rejeitada

A coluna W se chama "Código" em vez de "SKU". A planilha é **rejeitada inteira**,
nada é gravado, e a mensagem mostra a coluna que falta (RN21).

## 4. `vendas-teste-aviso.xlsx` — aviso do ML e situações sem data

O relatório traz a linha de aviso "Não foi possível exibir alguns dados..." antes da
data, então a data desce para a linha 5 e o cabeçalho para a linha 7. A planilha é
**importada normalmente** e a tela mostra um alerta para exportar de novo (reimportar
não duplica nada, RN06). O aviso também fica no relatório do histórico.

Resultado esperado: **5 importadas, 0 ignoradas**, mais o alerta.

| Venda (final) | Estado | Data limite | Regra |
|---|---|---|---|
| …020 | Informe a NF-e já emitida | Próximo dia de coleta | RN12 |
| …021 | Pronto para coleta | Hoje (data do relatório) | — |
| …022 | Etiqueta impressa | Hoje | — |
| …023 | Etiqueta pronta para impressão | Hoje | — |
| …024 | Envio reagendado (SKU ZZ9999) | Hoje, drop "SKU sem cadastro" | RN07 |

## Importar de novo do zero

Se as vendas já estiverem cadastradas, a planilha 1 não cria nada (RN06). Para repetir
a demonstração, use um banco limpo ou mude o número `base` em
`scripts/gerar_planilhas_teste.py`.
