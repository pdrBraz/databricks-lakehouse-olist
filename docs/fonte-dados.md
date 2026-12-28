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
