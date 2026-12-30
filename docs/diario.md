# Diário do projeto

Resumo do que fiz em cada etapa, do que encontrei nos dados e do que aprendi.

## Etapa 1: ambiente

**O que fiz:** criei o repositório, o script que baixa e confere os dados e a
estrutura no Unity Catalog: catálogo `portfolio`, schemas `bronze`, `silver` e
`gold` e o volume `landing`.

**O que vi:** o arquivo de avaliações tem 99.224 registros em 104.719 linhas,
porque os comentários têm quebras de linha.

## Etapa 2: Bronze

**O que fiz:** enviei os 9 CSVs ao volume e carreguei as tabelas com Auto Loader,
sem corrigir nada. O notebook compara cada tabela com a origem e falha se houver
diferença.

**O que vi:** os 1.550.922 registros chegaram completos, e rodar de novo não
duplicou nenhuma linha.

## Etapa 3: Silver

**O que fiz:** medi a qualidade da Bronze antes de definir as regras e
criei o notebook que tipa, valida e grava as tabelas com `MERGE`. Linhas que não dão
para usar vão para a quarentena, com o motivo. As estranhas, mas úteis, ficam na
Silver com um alerta.

**O que decidi:** manter os pedidos com datas incoerentes, com alerta. A venda
aconteceu, e tirá-los deixaria a receita incompleta.

**O que vi:**

- Nenhuma chave repetida nas 8 tabelas principais e nenhum item sem pedido,
  produto ou vendedor.
- A geolocalização tem 1.000.163 linhas para 19.015 CEPs, com 42 coordenadas fora
  do Brasil.
- 166 pedidos têm postagem antes da compra, e 23 têm entrega antes da postagem.
- 610 produtos estão sem categoria, e 2 categorias estão sem tradução.
- Em 260 pedidos, a soma dos itens não bate com o valor pago.
- As somas de preço, frete e pagamentos da Silver são iguais às da origem.

## Etapa 4: Gold

**O que fiz:** criei a tabela de vendas (`fato_vendas`), as dimensões de cliente,
produto, vendedor, tempo e localização, e resumos por mês, categoria e UF. Sobre os
resumos, montei um dashboard de vendas, entregas e avaliações.

**O que decidi:** pedidos cancelados e indisponíveis ficam na fato, marcados, mas
fora da receita. A receita válida é de R$ 13.494.400,74.

**O que vi:**

- Itens, preço e frete são iguais na Bronze, na Silver e na Gold.
- O valor pago é R$ 165.318,88 maior que o dos itens com frete. Quase tudo vem de
  pedidos sem itens, a maioria indisponível ou cancelada.
- Novembro de 2017 foi o mês de maior receita, com R$ 1.003.862,14.
- São Paulo recebe em 8,7 dias, em média, e Roraima em 29,3.
- Março de 2018 teve 19% de entregas atrasadas e a menor nota média entre os meses
  completos (3,76).

## O que aprendi

- **Registro não é o mesmo que linha.** Sem `multiLine`, as avaliações teriam
  entrado quebradas e a contagem não fecharia.
- **Carga incremental precisa de memória.** O Auto Loader guarda quais arquivos já
  leu, e é isso que permite rodar de novo sem duplicar.
- **Medir antes de criar regras.** O planejamento previa duplicados e valores
  em formatos mistos, mas os problemas reais eram outros.

## Comparação com a minha experiência

No trabalho, fui responsável de ponta a ponta por uma migração de integrações de
SQL Server para GCP, usando IA como ferramenta de apoio: engenharia, governança,
revisão e criação das tarefas.

**Parecido:**

- Os dados também passavam por camadas: cru, tratado e pronto para BI.
- A conferência era a mesma: contagem de linhas e soma de valores entre origem e
  destino.
- As decisões técnicas também eram minhas.

**Mais fácil aqui:**

- O ambiente já vem pronto, com processamento, catálogo e SQL no mesmo lugar. No
  trabalho, acessos, permissões e infraestrutura também eram parte do esforço.
- Os dados são públicos e documentados. Lá, eu também precisava entender as regras
  de negócio e tratar a qualidade dos dados de cada integração.
