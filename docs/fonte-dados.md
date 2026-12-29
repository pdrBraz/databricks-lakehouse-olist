# Fonte de dados

**Brazilian E-Commerce Public Dataset by Olist**, no Kaggle:
<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

Pedidos reais e anonimizados de 2016 a 2018. Licença CC BY-NC-SA 4.0 (confirme
na página do Kaggle): exige atribuição e não permite uso comercial. Por isso, e
pelo tamanho, os CSVs não são versionados.

## Como obter

```bash
python scripts/baixar_olist.py
```

Se o download direto falhar, baixe o zip pelo site, extraia os 9 CSVs em `data/`
e rode `python scripts/baixar_olist.py --so-conferir`.

## Registros e linhas não são a mesma coisa

Campos de texto livre, como o comentário das avaliações, podem ter quebras de
linha. O script mostra registros e linhas físicas separadamente. A leitura na
Bronze precisa de `multiLine`, senão um registro vira vários e a reconciliação
não fecha.

Medido no download de 2026-12-28 (121 MB no total). Os registros são a linha de
base para a reconciliação origem x destino:

| Arquivo | Registros | Linhas físicas |
|---|---:|---:|
| olist_customers_dataset | 99.441 | 99.441 |
| olist_geolocation_dataset | 1.000.163 | 1.000.163 |
| olist_order_items_dataset | 112.650 | 112.650 |
| olist_order_payments_dataset | 103.886 | 103.886 |
| olist_order_reviews_dataset | **99.224** | **104.719** |
| olist_orders_dataset | 99.441 | 99.441 |
| olist_products_dataset | 32.951 | 32.951 |
| olist_sellers_dataset | 3.095 | 3.095 |
| product_category_name_translation | 71 | 71 |

## Envio ao volume

Cada arquivo vai para a pasta da sua tabela em `/Volumes/portfolio/bronze/landing`:

| Arquivo | Pasta |
|---|---|
| olist_customers_dataset.csv | `customers` |
| olist_geolocation_dataset.csv | `geolocation` |
| olist_order_items_dataset.csv | `order_items` |
| olist_order_payments_dataset.csv | `order_payments` |
| olist_order_reviews_dataset.csv | `order_reviews` |
| olist_orders_dataset.csv | `orders` |
| olist_products_dataset.csv | `products` |
| olist_sellers_dataset.csv | `sellers` |
| product_category_name_translation.csv | `category_translation` |

Com as pastas montadas localmente em `landing/`, a Databricks CLI envia tudo:

```bash
databricks fs cp -r landing dbfs:/Volumes/portfolio/bronze/landing
```
