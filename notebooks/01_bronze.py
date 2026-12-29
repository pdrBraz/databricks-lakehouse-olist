# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Bronze
# MAGIC Leva os CSVs do volume `landing` para tabelas Delta, **sem corrigir nada**: todas as colunas
# MAGIC de origem ficam como texto. Só entram três metadados: `_arquivo_origem`, `_ingerido_em` e `_hash_linha`.
# MAGIC
# MAGIC A ingestão usa Auto Loader com `availableNow`: processa só os arquivos novos e encerra.
# MAGIC Reexecutar o notebook não duplica dados.

# COMMAND ----------

from pyspark.sql import functions as F

CATALOGO = "portfolio"
SCHEMA = f"{CATALOGO}.bronze"
LANDING = f"/Volumes/{CATALOGO}/bronze/landing"
CONTROLE = f"/Volumes/{CATALOGO}/bronze/checkpoints"

# Registros por arquivo, medidos na origem (docs/fonte-dados.md)
REGISTROS_ORIGEM = {
    "customers": 99_441,
    "geolocation": 1_000_163,
    "order_items": 112_650,
    "order_payments": 103_886,
    "order_reviews": 99_224,
    "orders": 99_441,
    "products": 32_951,
    "sellers": 3_095,
    "category_translation": 71,
}

# COMMAND ----------

# MAGIC %md
# MAGIC O controle do Auto Loader fica em um volume próprio, para o `landing` guardar só os originais.

# COMMAND ----------

spark.sql(
    f"CREATE VOLUME IF NOT EXISTS {SCHEMA}.checkpoints "
    "COMMENT 'Controle do Auto Loader: checkpoints e schemas'"
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Ingestão
# MAGIC `multiLine` é obrigatório: os comentários das avaliações têm quebras de linha dentro do campo.

# COMMAND ----------


def ingerir(tabela: str):
    """Inicia a carga dos arquivos novos de uma tabela e devolve a query."""
    controle = f"{CONTROLE}/{tabela}"
    bruto = (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("cloudFiles.inferColumnTypes", "false")  # tudo string
        .option("cloudFiles.schemaLocation", f"{controle}/schema")
        .option("header", "true")
        .option("multiLine", "true")
        .option("quote", '"')
        .option("escape", '"')
        .load(f"{LANDING}/{tabela}")
    )
    colunas = [c for c in bruto.columns if c != "_rescued_data"]
    # to_json preserva nome e posição, então nulo e texto vazio não se confundem
    linha = F.to_json(F.struct(*colunas), {"ignoreNullFields": "false"})
    return (
        bruto.withColumn("_arquivo_origem", F.col("_metadata.file_path"))
        .withColumn("_ingerido_em", F.current_timestamp())
        .withColumn("_hash_linha", F.sha2(linha, 256))
        .writeStream.option("checkpointLocation", f"{controle}/checkpoint")
        .trigger(availableNow=True)
        .toTable(f"{SCHEMA}.{tabela}")
    )


for tabela in REGISTROS_ORIGEM:
    ingerir(tabela).awaitTermination()
    print(f"{tabela}: ok")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Reconciliação origem x Bronze
# MAGIC Falha o notebook se alguma contagem divergir ou se alguma linha não couber nas colunas esperadas.

# COMMAND ----------

resultado = []
for tabela, origem in REGISTROS_ORIGEM.items():
    df = spark.table(f"{SCHEMA}.{tabela}")
    linhas, resgatadas = df.agg(
        F.count("*"), F.count("_rescued_data")
    ).first()
    resultado.append((tabela, origem, linhas, linhas - origem, resgatadas))

display(
    spark.createDataFrame(
        resultado, "tabela string, origem long, bronze long, diferenca long, resgatadas long"
    )
)

divergentes = [r for r in resultado if r[3] != 0 or r[4] != 0]
if divergentes:
    raise ValueError(f"Reconciliação falhou: {divergentes}")

dbutils.notebook.exit("Reconciliação OK: " + str({r[0]: r[2] for r in resultado}))
