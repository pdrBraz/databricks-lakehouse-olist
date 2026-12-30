# Registro de tempo por etapa

| Etapa | Estimativa tradicional | Tempo real | Onde usei IA como ferramenta | O que eu revisei/decidi |
|---|---|---|---|---|
| 1. Ambiente | 1 dia | 2 a 4 horas | Estrutura do repo, setup do Unity Catalog, script de download com testes, documentação da fonte | Tratei a IA como ferramenta de apoio na documentação, defini a conta usada nos commits, executei o setup no Databricks e fiz o merge do PR |
| 2. Bronze | 2-3 dias | até 1 hora | Envio dos CSVs ao volume, notebook de ingestão com Auto Loader, reconciliação e documentação | Aprovei o plano da ingestão, vi o código do notebook antes de publicar e autorizei o PR |
| 3. Silver | 2-3 dias | 1 a 2 horas | Análise de qualidade da Bronze, notebook com MERGE, quarentena e data contract, testes e rascunho do diário | Decidi manter com alerta os pedidos de datas incoerentes, vi o código do notebook e contei a comparação com a minha experiência no diário |
| 4. Gold | 2 dias | 2 a 4 horas | Análise da Silver, notebook com o modelo dimensional, reconciliação e data contract, dashboard e rascunho do diário | Decidi deixar cancelados e indisponíveis fora da receita, revisei a explicação do código e conferi o dashboard no Databricks |
| 5. Produção/README | 1-2 dias |  |  |  |
