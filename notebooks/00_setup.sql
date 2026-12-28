-- Databricks notebook source
-- MAGIC %md
-- MAGIC # 00 · Setup do Unity Catalog
-- MAGIC Cria a estrutura `catálogo.schema.objeto` do projeto. Pode ser reexecutado: tudo usa `IF NOT EXISTS`.
-- MAGIC
-- MAGIC Se `CREATE CATALOG` falhar com erro de *storage root*, crie `portfolio` em
-- MAGIC **Catalog > + > Create a catalog**, com o armazenamento padrão, e rode de novo.

-- COMMAND ----------

CREATE CATALOG IF NOT EXISTS portfolio
COMMENT 'Projeto de portfólio: lakehouse Olist (dados públicos)';

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS portfolio.bronze
COMMENT 'Dados como chegaram da origem, tudo string, com metadados de ingestão';

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS portfolio.silver
COMMENT 'Dados tipados, deduplicados e validados; inválidos vão para quarentena';

-- COMMAND ----------

CREATE SCHEMA IF NOT EXISTS portfolio.gold
COMMENT 'Modelo dimensional e marts prontos para BI';

-- COMMAND ----------

-- MAGIC %md
-- MAGIC O volume é a zona de pouso: guarda os CSVs originais, antes de virarem tabelas Delta.

-- COMMAND ----------

CREATE VOLUME IF NOT EXISTS portfolio.bronze.landing
COMMENT 'CSVs originais do Olist, um diretório por tabela';

-- COMMAND ----------

-- Conferência: deve listar bronze, silver e gold
SHOW SCHEMAS IN portfolio;

-- COMMAND ----------

-- Conferência: deve listar landing
SHOW VOLUMES IN portfolio.bronze;
