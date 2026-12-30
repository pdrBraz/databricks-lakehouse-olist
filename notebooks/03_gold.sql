-- Databricks notebook source
-- MAGIC %md
-- MAGIC # 03 · Gold
-- MAGIC Modelo dimensional pronto para BI: a tabela `fato_vendas` no centro, ligada às dimensões, e resumos
-- MAGIC (`mart_*`) já calculados.
-- MAGIC
-- MAGIC **Regra de receita:** pedidos cancelados e indisponíveis ficam na fato com `venda_valida = false`.
-- MAGIC Os resumos somam só as vendas válidas.
-- MAGIC
-- MAGIC As tabelas são recriadas a cada execução a partir da Silver, então reexecutar não duplica nada.

-- COMMAND ----------

USE CATALOG portfolio;

-- COMMAND ----------

USE SCHEMA gold;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Dimensões

-- COMMAND ----------

-- Os meses fora de 2017-01 a 2018-08 têm poucos pedidos e distorcem comparações
CREATE OR REPLACE TABLE dim_tempo
COMMENT 'Calendário, uma linha por dia' AS
SELECT
  data,
  year(data) AS ano,
  quarter(data) AS trimestre,
  month(data) AS mes,
  element_at(
    array('janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
          'setembro', 'outubro', 'novembro', 'dezembro'), month(data)) AS nome_mes,
  date_format(data, 'yyyy-MM') AS ano_mes,
  element_at(
    array('domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'),
    dayofweek(data)) AS dia_semana,
  data BETWEEN DATE'2017-01-01' AND DATE'2018-08-31' AS mes_completo
FROM (SELECT explode(sequence(DATE'2016-01-01', DATE'2018-12-31')) AS data);

-- COMMAND ----------

-- Inclui também os CEPs de clientes e vendedores que não têm coordenadas na origem
CREATE OR REPLACE TABLE dim_localizacao
COMMENT 'Uma linha por prefixo de CEP' AS
WITH usados AS (
  SELECT customer_zip_code_prefix AS cep, customer_city AS cidade, customer_state AS uf
  FROM silver.customers
  UNION ALL
  SELECT seller_zip_code_prefix, seller_city, seller_state FROM silver.sellers
),
sem_coordenadas AS (
  SELECT cep, min(struct(cidade, uf)) AS l
  FROM usados
  WHERE cep NOT IN (SELECT zip_code_prefix FROM silver.geolocation)
  GROUP BY cep
),
todos AS (
  SELECT zip_code_prefix AS cep, city AS cidade, state AS uf, lat AS latitude, lng AS longitude
  FROM silver.geolocation
  UNION ALL
  SELECT cep, l.cidade, l.uf, NULL, NULL FROM sem_coordenadas
)
SELECT
  cep, cidade, uf,
  CASE
    WHEN uf IN ('AC', 'AM', 'AP', 'PA', 'RO', 'RR', 'TO') THEN 'Norte'
    WHEN uf IN ('AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE') THEN 'Nordeste'
    WHEN uf IN ('DF', 'GO', 'MS', 'MT') THEN 'Centro-Oeste'
    WHEN uf IN ('ES', 'MG', 'RJ', 'SP') THEN 'Sudeste'
    WHEN uf IN ('PR', 'RS', 'SC') THEN 'Sul'
  END AS regiao,
  latitude, longitude
FROM todos;

-- COMMAND ----------

-- customer_id muda a cada pedido; quem identifica a pessoa é customer_unique_id
CREATE OR REPLACE TABLE dim_cliente
COMMENT 'Uma linha por pessoa, com o endereço do pedido mais recente' AS
SELECT
  c.customer_unique_id AS id_cliente,
  max_by(c.customer_zip_code_prefix, struct(o.order_purchase_timestamp, o.order_id)) AS cep,
  max_by(c.customer_city, struct(o.order_purchase_timestamp, o.order_id)) AS cidade,
  max_by(c.customer_state, struct(o.order_purchase_timestamp, o.order_id)) AS uf,
  to_date(min(o.order_purchase_timestamp)) AS primeira_compra,
  count(*) AS pedidos
FROM silver.customers c
JOIN silver.orders o USING (customer_id)
GROUP BY c.customer_unique_id;

-- COMMAND ----------

CREATE OR REPLACE TABLE dim_produto
COMMENT 'Uma linha por produto' AS
SELECT
  product_id AS id_produto,
  product_category_name AS categoria,
  product_category_name_english AS categoria_ingles,
  product_weight_g AS peso_g,
  product_length_cm * product_height_cm * product_width_cm AS volume_cm3,
  product_photos_qty AS fotos
FROM silver.products;

-- COMMAND ----------

CREATE OR REPLACE TABLE dim_vendedor
COMMENT 'Uma linha por vendedor' AS
SELECT
  seller_id AS id_vendedor,
  seller_zip_code_prefix AS cep,
  seller_city AS cidade,
  seller_state AS uf
FROM silver.sellers;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Fato
-- MAGIC Uma linha por item do pedido. Prazo e nota são **do pedido**: para não contar o mesmo pedido mais de
-- MAGIC uma vez, use `WHERE primeira_linha_pedido` ao calcular médias dessas colunas.

-- COMMAND ----------

CREATE OR REPLACE TABLE fato_vendas
COMMENT 'Uma linha por item vendido' AS
WITH notas AS (
  -- Um pedido pode ter mais de uma avaliação
  SELECT order_id, avg(review_score) AS nota FROM silver.order_reviews GROUP BY order_id
)
SELECT
  i.order_id AS id_pedido,
  i.order_item_id AS id_item,
  to_date(o.order_purchase_timestamp) AS data_compra,
  c.customer_unique_id AS id_cliente,
  i.product_id AS id_produto,
  i.seller_id AS id_vendedor,
  c.customer_zip_code_prefix AS cep_entrega,
  o.order_status AS status_pedido,
  o.order_status NOT IN ('canceled', 'unavailable') AS venda_valida,
  row_number() OVER (PARTITION BY i.order_id ORDER BY i.order_item_id) = 1 AS primeira_linha_pedido,
  i.price AS preco,
  i.freight_value AS frete,
  i.price + i.freight_value AS valor_total,
  -- Prazo só para pedidos entregues e com datas coerentes
  CASE WHEN o.order_status = 'delivered' AND size(o._alertas) = 0
    THEN datediff(o.order_delivered_customer_date, o.order_purchase_timestamp) END AS dias_entrega,
  CASE WHEN o.order_status = 'delivered' AND size(o._alertas) = 0
    THEN to_date(o.order_delivered_customer_date) > to_date(o.order_estimated_delivery_date)
  END AS entregue_com_atraso,
  n.nota AS nota_pedido,
  size(o._alertas) > 0 AS datas_incoerentes
FROM silver.order_items i
JOIN silver.orders o USING (order_id)
JOIN silver.customers c USING (customer_id)
LEFT JOIN notas n USING (order_id);

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Resumos para o dashboard
-- MAGIC Receita é a soma dos preços, sem frete. Ticket médio é receita dividida por pedidos.

-- COMMAND ----------

CREATE OR REPLACE TABLE mart_vendas_mes
COMMENT 'Vendas válidas por mês da compra' AS
SELECT
  t.ano_mes,
  t.mes_completo,
  count_if(f.primeira_linha_pedido) AS pedidos,
  count(*) AS itens,
  sum(f.preco) AS receita,
  sum(f.frete) AS frete,
  round(sum(f.preco) / count_if(f.primeira_linha_pedido), 2) AS ticket_medio,
  round(avg(f.dias_entrega) FILTER (WHERE f.primeira_linha_pedido), 1) AS dias_entrega_medio,
  round(100 * avg(int(f.entregue_com_atraso)) FILTER (WHERE f.primeira_linha_pedido), 1) AS pct_atraso,
  round(avg(f.nota_pedido) FILTER (WHERE f.primeira_linha_pedido), 2) AS nota_media
FROM fato_vendas f
JOIN dim_tempo t ON f.data_compra = t.data
WHERE f.venda_valida
GROUP BY t.ano_mes, t.mes_completo;

-- COMMAND ----------

-- Um pedido com duas categorias conta nas duas; não some a coluna pedidos entre categorias
CREATE OR REPLACE TABLE mart_vendas_categoria
COMMENT 'Vendas válidas por categoria de produto' AS
SELECT
  p.categoria,
  p.categoria_ingles,
  count(DISTINCT f.id_pedido) AS pedidos,
  count(*) AS itens,
  sum(f.preco) AS receita,
  round(avg(f.preco), 2) AS preco_medio,
  round(100 * sum(f.preco) / sum(sum(f.preco)) OVER (), 2) AS pct_receita
FROM fato_vendas f
JOIN dim_produto p USING (id_produto)
WHERE f.venda_valida
GROUP BY p.categoria, p.categoria_ingles;

-- COMMAND ----------

CREATE OR REPLACE TABLE mart_vendas_uf
COMMENT 'Vendas válidas por UF de entrega' AS
SELECT
  l.uf,
  l.regiao,
  count_if(f.primeira_linha_pedido) AS pedidos,
  sum(f.preco) AS receita,
  round(sum(f.preco) / count_if(f.primeira_linha_pedido), 2) AS ticket_medio,
  round(sum(f.frete) / count_if(f.primeira_linha_pedido), 2) AS frete_medio_pedido,
  round(avg(f.dias_entrega) FILTER (WHERE f.primeira_linha_pedido), 1) AS dias_entrega_medio,
  round(100 * avg(int(f.entregue_com_atraso)) FILTER (WHERE f.primeira_linha_pedido), 1) AS pct_atraso,
  round(avg(f.nota_pedido) FILTER (WHERE f.primeira_linha_pedido), 2) AS nota_media
FROM fato_vendas f
JOIN dim_localizacao l ON f.cep_entrega = l.cep
WHERE f.venda_valida
GROUP BY l.uf, l.regiao;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Reconciliação
-- MAGIC A primeira tabela prova que nada se perdeu entre as camadas. A segunda explica por que o valor dos itens
-- MAGIC não é igual ao valor pago.

-- COMMAND ----------

CREATE OR REPLACE TABLE reconciliacao_camadas
COMMENT 'Itens, preço e frete em cada camada' AS
WITH b AS (
  SELECT count(*) AS itens, sum(CAST(price AS DECIMAL(10, 2))) AS preco,
         sum(CAST(freight_value AS DECIMAL(10, 2))) AS frete
  FROM bronze.order_items
),
s AS (
  SELECT count(*) AS itens, sum(price) AS preco, sum(freight_value) AS frete FROM silver.order_items
),
g AS (
  SELECT count(*) AS itens, sum(preco) AS preco, sum(frete) AS frete FROM fato_vendas
)
SELECT 'itens' AS medida, CAST(b.itens AS DECIMAL(18, 2)) AS bronze,
       CAST(s.itens AS DECIMAL(18, 2)) AS silver, CAST(g.itens AS DECIMAL(18, 2)) AS gold
FROM b, s, g
UNION ALL
SELECT 'preco', b.preco, s.preco, g.preco FROM b, s, g
UNION ALL
SELECT 'frete', b.frete, s.frete, g.frete FROM b, s, g;

-- COMMAND ----------

CREATE OR REPLACE TABLE reconciliacao_pagamentos
COMMENT 'Do valor dos itens ao valor pago' AS
WITH itens AS (
  SELECT id_pedido, sum(valor_total) AS valor FROM fato_vendas GROUP BY id_pedido
),
pagos AS (
  SELECT order_id AS id_pedido, sum(payment_value) AS valor FROM silver.order_payments GROUP BY order_id
),
j AS (
  SELECT i.valor AS item, p.valor AS pago FROM itens i FULL JOIN pagos p USING (id_pedido)
)
SELECT 1 AS ordem, 'Valor dos itens com frete' AS componente, sum(item) AS valor FROM j
UNION ALL
SELECT 2, 'Pago em pedidos sem itens', sum(pago) FROM j WHERE item IS NULL
UNION ALL
SELECT 3, 'Itens sem pagamento registrado', -sum(item) FROM j WHERE pago IS NULL
UNION ALL
SELECT 4, 'Diferença em pedidos com itens e pagamento', sum(pago - item) FROM j
UNION ALL
SELECT 5, 'Valor pago', sum(pago) FROM j;

-- COMMAND ----------

SELECT * FROM reconciliacao_camadas;

-- COMMAND ----------

SELECT * FROM reconciliacao_pagamentos ORDER BY ordem;

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## Data contract
-- MAGIC A última célula falha o notebook se alguma garantia tiver violações.

-- COMMAND ----------

CREATE OR REPLACE TABLE contrato_gold
COMMENT 'Resultado da última checagem do data contract da Gold' AS
WITH validas AS (SELECT sum(preco) AS receita FROM fato_vendas WHERE venda_valida)
SELECT 'fato_vendas: chave repetida' AS garantia,
       count(*) - count(DISTINCT id_pedido, id_item) AS violacoes FROM fato_vendas
UNION ALL SELECT 'dim_cliente: chave repetida', count(*) - count(DISTINCT id_cliente) FROM dim_cliente
UNION ALL SELECT 'dim_produto: chave repetida', count(*) - count(DISTINCT id_produto) FROM dim_produto
UNION ALL SELECT 'dim_vendedor: chave repetida', count(*) - count(DISTINCT id_vendedor) FROM dim_vendedor
UNION ALL SELECT 'dim_localizacao: chave repetida', count(*) - count(DISTINCT cep) FROM dim_localizacao
UNION ALL SELECT 'dim_localizacao: sem região', count_if(regiao IS NULL) FROM dim_localizacao
UNION ALL SELECT 'fato sem cliente', count(*) FROM fato_vendas LEFT ANTI JOIN dim_cliente USING (id_cliente)
UNION ALL SELECT 'fato sem produto', count(*) FROM fato_vendas LEFT ANTI JOIN dim_produto USING (id_produto)
UNION ALL SELECT 'fato sem vendedor', count(*) FROM fato_vendas LEFT ANTI JOIN dim_vendedor USING (id_vendedor)
UNION ALL SELECT 'fato sem data', count(*) FROM fato_vendas f LEFT ANTI JOIN dim_tempo t ON f.data_compra = t.data
UNION ALL SELECT 'fato sem localização', count(*) FROM fato_vendas f LEFT ANTI JOIN dim_localizacao l ON f.cep_entrega = l.cep
UNION ALL SELECT 'prazo negativo', count_if(dias_entrega < 0) FROM fato_vendas
UNION ALL SELECT 'camadas com valores diferentes', count_if(bronze <> silver OR silver <> gold) FROM reconciliacao_camadas
UNION ALL SELECT 'pagamentos: componentes não fecham',
       int(sum(CASE WHEN ordem < 5 THEN valor ELSE -valor END) <> 0) FROM reconciliacao_pagamentos
UNION ALL SELECT 'mart_vendas_mes: receita diferente da fato',
       int((SELECT sum(receita) FROM mart_vendas_mes) <> receita) FROM validas
UNION ALL SELECT 'mart_vendas_categoria: receita diferente da fato',
       int((SELECT sum(receita) FROM mart_vendas_categoria) <> receita) FROM validas
UNION ALL SELECT 'mart_vendas_uf: receita diferente da fato',
       int((SELECT sum(receita) FROM mart_vendas_uf) <> receita) FROM validas;

-- COMMAND ----------

SELECT * FROM contrato_gold ORDER BY violacoes DESC, garantia;

-- COMMAND ----------

SELECT assert_true(
  count_if(violacoes IS DISTINCT FROM 0) = 0,
  concat('Data contract quebrado: ', concat_ws('; ', collect_list(CASE WHEN violacoes IS DISTINCT FROM 0 THEN garantia END)))
) FROM contrato_gold;
