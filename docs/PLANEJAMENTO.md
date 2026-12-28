# Planejamento — Migração para Databricks (portfólio)

## A história que o projeto conta
Pedro fez em produção, no trabalho, a migração de integrações SQL Server
para GCP usando IA como ferramenta de apoio, entregando em muito menos
tempo que a estimativa tradicional. Este projeto recria o mesmo padrão em
Databricks (dados públicos/sintéticos) e documenta, com números, o ganho
de eficiência de ter a IA entre as ferramentas de trabalho — sem inflar nada.

## Como medir a eficiência (honesto e auditável)
Para cada etapa, registrar em `docs/registro-tempo.md`:
- Estimativa tradicional (sem IA): horas/dias que um júnior/pleno levaria.
- Tempo real, com IA como ferramenta: sessões cronometradas.
- Onde a IA foi usada como ferramenta, o que o Pedro revisou/decidiu e erros que ele pegou.
O README final mostra a tabela comparativa e o percentual de redução.

## Etapas e estimativas de referência
1. Ambiente + Unity Catalog + GitHub — tradicional: 1 dia; meta: 1 sessão.
2. Bronze (ingestão incremental, Delta) — tradicional: 2-3 dias; meta: 1-2 sessões.
3. Silver (limpeza, data contract, validações) — tradicional: 2-3 dias; meta: 1-2 sessões.
4. Gold (modelagem + reconciliação origem x destino) — tradicional: 2 dias; meta: 1 sessão.
5. Workflows agendado + testes + CI + README final — tradicional: 1-2 dias; meta: 1 sessão.

## Publicação no GitHub
- Repositório público desde a etapa 1 (commits frequentes contam a história).
- README com arquitetura, tabela de eficiência e lições aprendidas.
- Nada de dados/código/nomes do empregador; só o padrão técnico.
