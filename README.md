# Databricks Lakehouse: Olist

Pipeline de dados no Databricks que leva os dados transacionais da Olist de
Bronze para Silver e Gold, prontos para BI.

O projeto recria, com dados públicos, o padrão de uma migração de integrações
SQL Server para GCP que fiz profissionalmente. Não contém dados nem código do
empregador.

## Arquitetura

```mermaid
flowchart LR
    A[9 CSVs Olist] --> L[Volume landing]
    L --> B[Bronze<br/>cru + metadados]
    B --> S[Silver<br/>tipado e validado]
    S --> Q[Quarentena<br/>inválidos + motivo]
    S --> G[Gold<br/>modelo dimensional]
    G --> D[Dashboard SQL]
```

Tecnologias: PySpark, Delta Lake e Unity Catalog, no Databricks Free Edition.

## Status

- [x] **1. Ambiente**: Unity Catalog, Git Folders e fonte de dados
- [x] **2. Bronze**: ingestão incremental para Delta
- [x] **3. Silver**: tipagem, deduplicação, data contract e quarentena
- [ ] **4. Gold** (em andamento): modelo dimensional e reconciliação origem x destino
- [ ] **5. Produção**: Workflow agendado, testes e CI

## Como reproduzir

1. Baixe os dados: `python scripts/baixar_olist.py`
2. No Databricks, conecte este repositório como Git Folder.
3. Execute `notebooks/00_setup.sql` para criar catálogo, schemas e volume.
4. Envie os CSVs ao volume `landing`, uma pasta por tabela ([como enviar](docs/fonte-dados.md#envio-ao-volume)).
5. Execute `notebooks/01_bronze.py` para carregar e reconciliar as 9 tabelas Bronze.
6. Execute `notebooks/02_silver.py` para tipar, validar e separar a quarentena.
7. Execute `notebooks/03_gold.sql` para criar o modelo dimensional e os resumos.
8. Em **Dashboards**, importe `dashboards/vendas_olist.lvdash.json` e escolha um SQL Warehouse.

Testes locais: `python -m unittest discover tests`

## Documentação

- [Planejamento](docs/PLANEJAMENTO.md)
- [Detalhamento das camadas](docs/DETALHAMENTO.md)
- [Fonte de dados](docs/fonte-dados.md)
- [Diário do projeto](docs/diario.md): passos, achados e aprendizados
- [Registro de tempo](docs/registro-tempo.md): estimativa tradicional x tempo real, usando IA como ferramenta de apoio
