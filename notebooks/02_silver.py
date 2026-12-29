# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Silver
# MAGIC Transforma a Bronze em tabelas tipadas e validadas. Cada problema tem um de dois destinos:
# MAGIC
# MAGIC - **Quarentena:** a linha não pode ser usada (chave nula, valor ilegível, referência inexistente).
# MAGIC   Sai da Silver e fica em `silver.quarentena`, com o conteúdo original e o motivo.
# MAGIC - **Alerta:** a linha é estranha, mas ainda útil. Fica na Silver, com o aviso em `_alertas`.
# MAGIC
# MAGIC A gravação é por `MERGE` na chave: reexecutar atualiza só o que mudou e não duplica.

# COMMAND ----------

from functools import reduce

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

BRONZE = "portfolio.bronze"
SILVER = "portfolio.silver"

quarentenas = []  # linhas rejeitadas de todas as tabelas
resumo = []  # (tabela, bronze, silver, quarentena, duplicadas, inseridas, atualizadas, removidas)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Funções comuns

# COMMAND ----------


def rotulos(regras: dict):
    """Lista os nomes das regras cuja condição SQL é verdadeira na linha."""
    if not regras:
        return F.array().cast("array<string>")
    return F.array_compact(
        F.array(*[F.when(F.expr(cond), F.lit(nome)) for nome, cond in regras.items()])
    )


def separar(tabela, chaves, tipos=None, motivos=None, alertas=None, referencias=None):
    """Lê a Bronze, manda as linhas inválidas para a quarentena e devolve as válidas, já tipadas.

    referencias: {coluna: tabela Silver em que o valor precisa existir}
    """
    tipos = tipos or {}
    df = spark.table(f"{BRONZE}.{tabela}")
    origem = [c for c in df.columns if not c.startswith("_")]

    regras = {f"chave_nula:{c}": f"{c} IS NULL" for c in chaves}
    for coluna, tipo in tipos.items():
        regras[f"tipo_invalido:{coluna}"] = (
            f"{coluna} IS NOT NULL AND try_cast({coluna} AS {tipo}) IS NULL"
        )
    regras |= motivos or {}

    for coluna, pai in (referencias or {}).items():
        existentes = spark.table(f"{SILVER}.{pai}").select(coluna, F.lit(True).alias(f"_em_{pai}"))
        df = df.join(existentes, coluna, "left")
        regras[f"sem_referencia:{pai}"] = f"_em_{pai} IS NULL"

    df = df.withColumn("_motivos", rotulos(regras)).withColumn("_alertas", rotulos(alertas or {}))

    quarentenas.append(
        df.where(F.size("_motivos") > 0).select(
            F.lit(tabela).alias("tabela"),
            F.col("_motivos").alias("motivos"),
            F.to_json(F.struct(*origem), {"ignoreNullFields": "false"}).alias("linha_original"),
            "_arquivo_origem",
            "_hash_linha",
        )
    )
    colunas = [
        F.expr(f"try_cast({c} AS {tipos[c]})").alias(c) if c in tipos else F.col(c) for c in origem
    ]
    return df.where(F.size("_motivos") == 0).select(
        *colunas, "_alertas", "_hash_linha", "_ingerido_em"
    )


def deduplicar(df: DataFrame, chaves) -> DataFrame:
    """Mantém a versão mais recente de cada chave."""
    ordem = Window.partitionBy(*chaves).orderBy(F.col("_ingerido_em").desc(), "_hash_linha")
    return df.withColumn("_n", F.row_number().over(ordem)).where("_n = 1").drop("_n")


def gravar(df: DataFrame, tabela: str, chaves):
    """MERGE pela chave. Só atualiza linhas com alguma diferença e remove as que saíram da origem."""
    destino = f"{SILVER}.{tabela}"
    comparadas = [c for c in df.columns if c not in chaves]
    df = df.withColumn("_atualizado_em", F.current_timestamp())
    if not spark.catalog.tableExists(destino):
        df.limit(0).write.saveAsTable(destino)
    df.createOrReplaceTempView("origem_silver")
    metricas = spark.sql(f"""
        MERGE INTO {destino} d
        USING origem_silver o
        ON {" AND ".join(f"d.{c} = o.{c}" for c in chaves)}
        WHEN MATCHED AND NOT ({" AND ".join(f"d.{c} <=> o.{c}" for c in comparadas)})
            THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
        WHEN NOT MATCHED BY SOURCE THEN DELETE
    """).first()
    return metricas.num_inserted_rows, metricas.num_updated_rows, metricas.num_deleted_rows


def processar(tabela, chaves, ajustar=None, **regras):
    """Fluxo padrão: separar, deduplicar, ajustar e gravar."""
    validas = separar(tabela, chaves, **regras)
    unicas = deduplicar(validas, chaves)
    metricas = gravar(ajustar(unicas) if ajustar else unicas, tabela, chaves)
    n_bronze = spark.table(f"{BRONZE}.{tabela}").count()
    n_validas = validas.count()
    n_silver = spark.table(f"{SILVER}.{tabela}").count()
    resumo.append(
        (tabela, n_bronze, n_silver, n_bronze - n_validas, n_validas - n_silver, *metricas)
    )
    print(resumo[-1])


# COMMAND ----------

# MAGIC %md
# MAGIC ## Cadastros: clientes, vendedores e produtos

# COMMAND ----------

processar(
    "customers",
    ["customer_id"],
    motivos={"cep_invalido": "NOT customer_zip_code_prefix RLIKE '^[0-9]{5}$'"},
)

processar(
    "sellers",
    ["seller_id"],
    motivos={"cep_invalido": "NOT seller_zip_code_prefix RLIKE '^[0-9]{5}$'"},
    alertas={"cidade_fora_do_padrao": "NOT seller_city RLIKE \"^[a-z' -]+$\""},
)

# COMMAND ----------

# Categorias que existem em products, mas faltam no arquivo de tradução
TRADUCOES_EXTRAS = [
    ("pc_gamer", "pc_gamer"),
    ("portateis_cozinha_e_preparadores_de_alimentos", "portable_kitchen_and_food_processors"),
    ("sem_categoria", "no_category"),
]


def ajustar_produtos(df):
    traducao = (
        spark.table(f"{BRONZE}.category_translation")
        .select("product_category_name", "product_category_name_english")
        .union(spark.createDataFrame(TRADUCOES_EXTRAS, "a string, b string"))
    )
    return (
        df.withColumnRenamed("product_name_lenght", "product_name_length")
        .withColumnRenamed("product_description_lenght", "product_description_length")
        .withColumn("product_weight_g", F.expr("nullif(product_weight_g, 0)"))
        .fillna({"product_category_name": "sem_categoria"})
        .join(traducao, "product_category_name", "left")
    )


processar(
    "products",
    ["product_id"],
    ajustar=ajustar_produtos,
    tipos={
        "product_name_lenght": "int",
        "product_description_lenght": "int",
        "product_photos_qty": "int",
        "product_weight_g": "int",
        "product_length_cm": "int",
        "product_height_cm": "int",
        "product_width_cm": "int",
    },
    alertas={"peso_zero": "try_cast(product_weight_g AS int) = 0"},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Pedidos
# MAGIC Datas incoerentes viram alerta, não quarentena: a venda aconteceu e a receita precisa continuar
# MAGIC completa. Cálculos de prazo devem ignorar os pedidos com alerta.

# COMMAND ----------

processar(
    "orders",
    ["order_id"],
    tipos={
        "order_purchase_timestamp": "timestamp",
        "order_approved_at": "timestamp",
        "order_delivered_carrier_date": "timestamp",
        "order_delivered_customer_date": "timestamp",
        "order_estimated_delivery_date": "timestamp",
    },
    alertas={
        "postagem_antes_da_compra": "try_cast(order_delivered_carrier_date AS timestamp)"
        " < try_cast(order_purchase_timestamp AS timestamp)",
        "entrega_antes_da_postagem": "try_cast(order_delivered_customer_date AS timestamp)"
        " < try_cast(order_delivered_carrier_date AS timestamp)",
        "entregue_sem_data": "order_status = 'delivered' AND order_delivered_customer_date IS NULL",
    },
    referencias={"customer_id": "customers"},
)

# COMMAND ----------

processar(
    "order_items",
    ["order_id", "order_item_id"],
    tipos={
        "order_item_id": "int",
        "shipping_limit_date": "timestamp",
        "price": "decimal(10,2)",
        "freight_value": "decimal(10,2)",
    },
    motivos={
        "preco_invalido": "try_cast(price AS decimal(10,2)) <= 0",
        "frete_negativo": "try_cast(freight_value AS decimal(10,2)) < 0",
    },
    referencias={"order_id": "orders", "product_id": "products", "seller_id": "sellers"},
)

processar(
    "order_payments",
    ["order_id", "payment_sequential"],
    tipos={
        "payment_sequential": "int",
        "payment_installments": "int",
        "payment_value": "decimal(10,2)",
    },
    motivos={
        "tipo_nao_definido": "payment_type = 'not_defined'",
        "valor_negativo": "try_cast(payment_value AS decimal(10,2)) < 0",
    },
    alertas={"parcelas_zero": "try_cast(payment_installments AS int) = 0"},
    referencias={"order_id": "orders"},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Avaliações
# MAGIC A chave é `review_id` + `order_id`: a mesma avaliação pode aparecer em mais de um pedido.

# COMMAND ----------


def ajustar_avaliacoes(df):
    for c in ("review_comment_title", "review_comment_message"):
        df = df.withColumn(c, F.expr(f"nullif(trim({c}), '')"))
    return df


processar(
    "order_reviews",
    ["review_id", "order_id"],
    ajustar=ajustar_avaliacoes,
    tipos={
        "review_score": "int",
        "review_creation_date": "timestamp",
        "review_answer_timestamp": "timestamp",
    },
    motivos={"nota_fora_da_escala": "try_cast(review_score AS int) NOT BETWEEN 1 AND 5"},
    referencias={"order_id": "orders"},
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Geolocalização
# MAGIC A origem tem vários pontos por CEP. A Silver guarda **uma linha por CEP**: mediana das coordenadas
# MAGIC e a cidade mais frequente, sem acentos. `pontos` diz quantas linhas da Bronze entraram no cálculo.

# COMMAND ----------

CEP = "geolocation_zip_code_prefix"

pontos = separar(
    "geolocation",
    [CEP],
    tipos={"geolocation_lat": "double", "geolocation_lng": "double"},
    motivos={
        "fora_do_brasil": "NOT (try_cast(geolocation_lat AS double) BETWEEN -34 AND 6"
        " AND try_cast(geolocation_lng AS double) BETWEEN -74 AND -34)"
    },
).withColumn(
    "city",
    F.translate(F.lower(F.trim("geolocation_city")), "áàâãäéêëíîïóôõöúüç", "aaaaaeeeiiioooouuc"),
)

# Desempate por nome, para o resultado ser sempre o mesmo
mais_frequente = Window.partitionBy(CEP).orderBy(F.desc("n"), "city", "geolocation_state")
cidades = (
    pontos.groupBy(CEP, "city", "geolocation_state")
    .agg(F.count("*").alias("n"))
    .withColumn("_n", F.row_number().over(mais_frequente))
    .where("_n = 1")
    .select(CEP, "city", F.col("geolocation_state").alias("state"))
)
ceps = (
    pontos.groupBy(CEP)
    .agg(
        F.round(F.expr("percentile(geolocation_lat, 0.5)"), 6).alias("lat"),
        F.round(F.expr("percentile(geolocation_lng, 0.5)"), 6).alias("lng"),
        F.count("*").alias("pontos"),
    )
    .join(cidades, CEP)
    .withColumnRenamed(CEP, "zip_code_prefix")
)
metricas_geo = gravar(ceps, "geolocation", ["zip_code_prefix"])
print("geolocation", metricas_geo)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Quarentena
# MAGIC É regravada a cada execução: mostra o que está rejeitado hoje, com as regras atuais.

# COMMAND ----------

(
    reduce(lambda a, b: a.unionByName(b), quarentenas)
    .withColumn("_avaliado_em", F.current_timestamp())
    .write.mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable(f"{SILVER}.quarentena")
)

display(
    spark.table(f"{SILVER}.quarentena")
    .select("tabela", F.explode("motivos").alias("motivo"))
    .groupBy("tabela", "motivo")
    .count()
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Data contract
# MAGIC Falha o notebook se alguma garantia for quebrada.

# COMMAND ----------

display(
    spark.createDataFrame(
        resumo,
        "tabela string, bronze long, silver long, quarentena long, duplicadas long,"
        " inseridas long, atualizadas long, removidas long",
    )
)

falhas = []


def garantir(nome: str, violacoes: int):
    print(f"{'ok   ' if violacoes == 0 else 'FALHA'} {nome}: {violacoes}")
    if violacoes:
        falhas.append(f"{nome}: {violacoes}")


CHAVES = {
    "customers": ["customer_id"],
    "sellers": ["seller_id"],
    "products": ["product_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "geolocation": ["zip_code_prefix"],
}
em_quarentena = {
    r["tabela"]: r["count"]
    for r in spark.table(f"{SILVER}.quarentena").groupBy("tabela").count().collect()
}

for tabela, chaves in CHAVES.items():
    df = spark.table(f"{SILVER}.{tabela}")
    nulas = " OR ".join(f"{c} IS NULL" for c in chaves)
    garantir(f"{tabela} sem chave nula", df.where(nulas).count())
    garantir(f"{tabela} sem chave repetida", df.count() - df.select(*chaves).distinct().count())

for tabela, bronze, silver, _, duplicadas, *_ in resumo:
    garantir(
        f"{tabela}: Bronze = Silver + quarentena + duplicadas",
        abs(bronze - silver - duplicadas - em_quarentena.get(tabela, 0)),
    )

usados = spark.table(f"{SILVER}.geolocation").agg(F.sum("pontos")).first()[0]
garantir(
    "geolocation: Bronze = pontos usados + quarentena",
    abs(spark.table(f"{BRONZE}.geolocation").count() - usados - em_quarentena.get("geolocation", 0)),
)

for filha, coluna, pai in [
    ("orders", "customer_id", "customers"),
    ("order_items", "order_id", "orders"),
    ("order_items", "product_id", "products"),
    ("order_items", "seller_id", "sellers"),
    ("order_payments", "order_id", "orders"),
    ("order_reviews", "order_id", "orders"),
]:
    orfas = spark.table(f"{SILVER}.{filha}").join(
        spark.table(f"{SILVER}.{pai}"), coluna, "left_anti"
    )
    garantir(f"{filha} sem {pai}", orfas.count())

garantir(
    "products sem tradução de categoria",
    spark.table(f"{SILVER}.products").where("product_category_name_english IS NULL").count(),
)

if falhas:
    raise ValueError(f"Data contract quebrado: {falhas}")

# COMMAND ----------

dbutils.notebook.exit(
    "Data contract OK | "
    + " | ".join(f"{r[0]}: {r[2]} (+{r[5]} ~{r[6]} -{r[7]})" for r in resumo)
    + f" | geolocation: +{metricas_geo[0]} ~{metricas_geo[1]} -{metricas_geo[2]}"
    + f" | quarentena: {em_quarentena}"
)
