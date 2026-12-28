# Detalhamento — do dado transacional cru ao BI

## Fonte escolhida: Olist Brazilian E-Commerce (Kaggle, público)
- ~100 mil pedidos reais (2016-2018), 9 tabelas relacionais transacionais:
  orders, order_items, order_payments, order_reviews, customers, products,
  sellers, geolocation, category_translation.
- Sujo de verdade: datas como texto, nulos, duplicados, categorias sem
  tradução, CEPs inconsistentes, status variados, valores em formatos mistos.
- Tamanho pequeno o bastante para o Databricks Free Edition, grande o
  bastante para provar o ponto. Espelha o trabalho real: banco transacional
  relacional -> modelo analítico para BI.

## Bronze — cru, sem tratamento
- CSVs originais pousam como estão em tabelas Delta (tudo string).
- Metadados de ingestão: arquivo, timestamp, hash da linha.
- Nada é descartado nem corrigido aqui. É a prova do "antes".

## Silver — tratamento e qualidade
- Tipagem real (datas, decimais, inteiros), padronização de textos/status.
- Deduplicação por chave + MERGE idempotente (reexecutar não duplica).
- Regras de qualidade com quarentena: linhas inválidas vão para tabela
  `quarentena` com o motivo, em vez de sumir silenciosamente.
- Conformidade: categorias traduzidas, CEP/UF validados, chaves íntegras.
- Data contract: contagem, nulos, unicidade e reconciliação por tabela.

## Gold — pronto para BI (modelo dimensional)
- Fato: `fato_vendas` (grão: item do pedido) com medidas de receita, frete,
  prazo de entrega e avaliação.
- Dimensões: `dim_cliente`, `dim_produto`, `dim_vendedor`, `dim_tempo`,
  `dim_localizacao`.
- Marts agregados: receita por mês/categoria/UF, ticket médio, atraso médio.
- Dashboard no Databricks SQL sobre a Gold, provando consumo de BI.

## Prova do ponto (números no README)
- Linhas por camada e por tabela; % em quarentena e motivos.
- Reconciliação Bronze x Silver x Gold (contagens e somas de receita).
- Antes/depois de exemplos reais de sujeira corrigida.
- Tabela de eficiência (estimativa tradicional x tempo real, com IA como
  ferramenta de apoio).

## Limites do Free Edition — como respeitar
- Volume Olist (~120 MB em CSV) cabe folgado; compute serverless pequeno.
- Sem clusters grandes, sem jobs contínuos: Workflow agendado 1x/dia ou manual.
- Delta + Unity Catalog nos recursos gratuitos disponíveis.
