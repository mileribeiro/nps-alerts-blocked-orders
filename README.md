# Automação de NPS e pedidos travados

Empresas que lidam com alto volume de pedidos e feedbacks precisam transformar
sinais dispersos em ações rápidas. Comentários de NPS, atrasos, problemas de
estoque e contatos de clientes costumam ficar em bases separadas, o que dificulta
a priorização das tratativas.

Este projeto mostra uma rotina em Python para apoiar dois problemas comuns de
operação e experiência do cliente:

- identificar feedbacks detratores e direcioná-los para a área responsável;
- encontrar pedidos travados por indisponibilidade de estoque e preparar o contato proativo com o cliente.

## Problema

Feedbacks negativos nem sempre indicam claramente qual time deve atuar. Um
comentário pode envolver entrega, atendimento, produto, cobrança ou uma
combinação de fatores. Quando essa leitura é manual, o processo tende a ser mais
lento e menos padronizado.

Ao mesmo tempo, pedidos com itens indisponíveis podem gerar atraso, aumento de
chamados e frustração. Identificar esses casos cedo permite que o atendimento
ofereça alternativas antes que o cliente precise reclamar.

## Solução

A automação cruza bases operacionais, padroniza os dados e cria saídas acionáveis
para o time:

- diagnóstico inicial das bases de NPS, pedidos e entregas;
- padronização de colunas e conversão de tipos;
- filtro diário de avaliações detratoras, considerando notas menores ou iguais a 6;
- classificação dos comentários com apoio de LLM por sentimento, área responsável e justificativa;
- geração de arquivos CSV de alerta por área de negócio;
- consolidação semanal dos feedbacks para leitura gerencial;
- identificação de pedidos com itens sem estoque ou sem cadastro;
- geração de mensagens personalizadas para contato proativo.

## Fluxo

1. Carregar as bases em formato de planilha.
2. Tratar campos numéricos, datas e textos.
3. Filtrar avaliações detratoras.
4. Classificar cada comentário com uma LLM.
5. Gerar alertas por área responsável.
6. Consolidar a leitura semanal.
7. Cruzar pedidos, estoque e clientes.
8. Criar mensagens de atendimento para pedidos travados.

## Tecnologias

- Python
- pandas
- Google Sheets API via gspread
- OpenAI API
- seaborn
- matplotlib

## Dados

Os links reais das planilhas foram substituídos por placeholders para evitar a
exposição de dados internos. No código público, eles aparecem neste formato:

```python
https://docs.google.com/spreadsheets/d/...
```

Para executar o projeto, substitua esses links por planilhas próprias com
estrutura equivalente.

## Execução

O script foi estruturado para rodar em Google Colab e usa autenticação com a
conta Google:

```python
from google.colab import auth
auth.authenticate_user()
```

Passos:

1. Instale as dependências do `requirements.txt`.
2. Substitua os links das planilhas por fontes próprias.
3. Informe uma chave da OpenAI quando solicitado.
4. Execute as células na ordem.

## Possíveis evoluções

- Criar bases sintéticas para demonstração pública ponta a ponta.
- Modularizar o código em funções e arquivos separados.
- Usar variáveis de ambiente para credenciais.
- Adicionar logs e tratamento de erros mais robusto.
- Enviar os alertas automaticamente por e-mail, Slack ou ferramenta de CRM.
- Criar um dashboard para acompanhar recorrência por área, sentimento e período.
