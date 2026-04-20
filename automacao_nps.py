# -*- coding: utf-8 -*-
"""Automacao NPS

Rotina em Python para transformar feedbacks de clientes e sinais operacionais
em alertas acionaveis para areas de negocio.

Os links das planilhas foram substituidos por placeholders para que o projeto
possa ser compartilhado publicamente sem expor bases internas.
"""

# @title Inicialização do ambiente

# Bibliotecas utilizadas na análise e na automação
import os
import gspread
from google.auth import default
import pandas as pd
from enum import Enum
from datetime import datetime, date, timedelta
from openai import OpenAI
import json
from getpass import getpass
from matplotlib import pyplot as plt
import seaborn as sns

# Autenticacao com Google Account para acesso ao Google Sheets via Google Colab
from google.colab import auth
auth.authenticate_user()

palette = ["#0051A2", "#FF3DAA", "#64DDE1", "#F2F2A4", "#F25F38", "#0074B7", "#FFDDEB"]
sns.set_palette(palette)

# Autorizacao de acesso a API do Google Sheets
creds, _ = default()
gc = gspread.authorize(creds)

# Cliente para classificacao dos comentarios com LLM
openai_api_key = getpass("Chave de API da OpenAI")
openai_client = OpenAI(api_key=openai_api_key)

# Carrega uma aba de Google Sheets em formato de DataFrame
def carregar_df(url: str) -> pd.DataFrame:
    sheet = gc.open_by_url(url).sheet1
    rows = sheet.get_all_values()
    df = pd.DataFrame(rows[1:], columns=rows[0])
    return df

"""# Parte I

## Diagnostico de experiencia do cliente

Feedbacks de clientes chegam em formatos abertos, espalhados e muitas vezes
dificeis de priorizar. Quando uma operacao recebe avaliacoes negativas, o maior
ponto critico e transformar esses comentarios em direcionamento rapido para as
areas responsaveis.

Esta primeira parte organiza as bases de NPS, pedidos e entregas para investigar
padroes, cruzar sinais e estruturar uma rotina de alertas para feedbacks
detratores.
"""

# @title Carregamento dos dados

# Bases operacionais usadas na analise
df_nps = carregar_df('https://docs.google.com/spreadsheets/d/...')
df_pedidos = carregar_df('https://docs.google.com/spreadsheets/d/...')
df_entregas= carregar_df('https://docs.google.com/spreadsheets/d/...')

"""### Análise Exploratória (EDA)"""

# @title Diagnóstico das Bases

def diagnostico_df(df, nome):
    print(f"{nome}")
    print("-" * 50)
    print("Shape:", df.shape)
    print("Tipos de Dados:\n", df.dtypes)
    print("\nValores Nulos:\n", df.isnull().sum())
    print("\nDuplicados:", df.duplicated().sum())
    print("=" * 50, "\n")

diagnostico_df(df_nps, "Base NPS")
diagnostico_df(df_pedidos, "Base Pedidos")
diagnostico_df(df_entregas, "Base Entregas")

"""#### Insights

1. Todas as colunas das três bases foram inicialmente identificadas com o tipo `object`, o que indica que os dados foram carregados como texto bruto (strings), mesmo para campos claramente numéricos ou temporais (datas).

  - Isso é comum quando os dados vêm de planilhas (Google Sheets, Excel), pois o pandas não infere automaticamente os tipos quando usamos listas de listas (via gspread).

2. A ausência de valores nulos e duplicações em todas as tabelas indica um bom padrão de integridade dos dados originais.

3. A partir desse diagnóstico, foi necessário aplicar um tratamento explícito para:
    - Converter colunas numéricas para `float/int`
    - Converter colunas temporais (datas) para `datetime`
    - Normalizar e limpar os textos
"""

# @title Tipagem das colunas relevantes

# Padronizacao da base de NPS
df_nps = df_nps.rename(columns={
    "Order ID": "order_id",
    "Rating": "rating",
    "Body": "body",
    "Datecreated": "created_at",
    "Dateadded": "added_at",
    "Client ID": "client_id",
    "Country": "country",
    "State": "state",
})
df_nps = df_nps[[
    "order_id",
    "rating",
    "body",
    "created_at",
    "added_at",
    "client_id",
    "country",
    "state",
]]
df_nps = df_nps.astype({
    "order_id": "string",
    "rating": "int64",
    "body": "string",
    "created_at": "datetime64[ns, UTC]",
    "added_at": "datetime64[ns, UTC]",
    "client_id": "string",
    "country": "string",
    "state": "string",
})

# Padronizacao da base de pedidos
df_pedidos = df_pedidos.rename(columns={
    "order_creation_date": "ordered_at",
    "Valor": "amount",
    "material_name": "material_name",
    "reference": "reference",
})
df_pedidos = df_pedidos[[
    "ordered_at",
    "amount",
    "material_name",
    "reference",
]].copy()
df_pedidos["amount"] = df_pedidos["amount"].str.replace(',', '.', regex=False) # Conversão de valor com vírgula decimal
df_pedidos = df_pedidos.astype({
    "ordered_at": "datetime64[ns]",
    "amount": "float64",
    "material_name": "string",
    "reference": "string"
})

# Padronizacao da base de entregas
df_entregas = df_entregas.rename(columns={
    "Código do Pedido": "order_code",
    "tipo_frete": "freight_type",
    "delivery_service": "delivery_service",
    "Dias de entrega": "delivery_days",
    "City": "city",
    "State": "state",
})
df_entregas = df_entregas[[
    "order_code",
    "freight_type",
    "delivery_service",
    "delivery_days",
    "city",
    "state",
]]
df_entregas = df_entregas.astype({
    "order_code": "string",
    "freight_type": "string",
    "delivery_service": "string",
    "delivery_days": "int64",
    "city": "string",
    "state": "string",
})
df_entregas["delivery_service"] = df_entregas["delivery_service"].fillna("").str.strip()
df_entregas.loc[df_entregas["delivery_service"] == "", "delivery_service"] = "não identificado"

"""## Automação

A automacao consiste em uma rotina diaria que identifica e analisa feedbacks de
avaliacoes negativas, definidos aqui como notas menores ou iguais a 6, ou seja,
os chamados detratores.

Para cada comentário identificado, é utilizada uma LLM (Large Language Model) da OpenAI para interpretar o sentimento transmitido e direcionar o feedback à área mais adequada para tratá-lo, dentre as seguintes categorias:

* Logística: Questões relacionadas a frete, prazos, embalagem ou manuseio.
* Produto: Problemas com a qualidade, funcionalidade ou expectativa do cliente em relação ao item recebido.
* Serviço do Cliente: Atendimento, suporte, cordialidade ou falta de informações claras.
* Financeiro: Erros de cobrança, descontos não aplicados, reembolsos ou métodos de pagamento.
* Outros: Feedbacks que não se encaixam claramente nas categorias anteriores.

Além disso, a automação gera uma explicação resumida para cada comentário, auxiliando as áreas responsáveis a entender rapidamente o contexto da insatisfação.

Essa rotina é executada diariamente e considera os feedbacks recebidos no dia anterior. Os dados processados são adicionados a uma planilha geral de alertas, e também são geradas planilhas específicas por área, que podem ser automaticamente encaminhadas por e-mail para os times responsáveis ao final da execução.

A planilha geral serve como base para uma automação complementar, de frequência semanal, que consolida os dados da semana para apontar as áreas que mais demandaram atenção sob a ótica dos clientes, fornecendo uma visão estratégica sobre a percepção da marca.
"""

# @title Utilitários
class BusinessArea(Enum):
    LOGISTICS = "Logística"
    PRODUCT = "Produto"
    CUSTOMER_SERVICE = "Atendimento ao Cliente"
    FINANCIAL = "Financeiro"
    OTHERS = "Outros"

class Sentiment(Enum):
    VERY_POSITIVE = "Muito Positivo"
    POSITIVE = "Positivo"
    NEUTRAL = "Neutro"
    NEGATIVE = "Negativo"
    VERY_NEGATIVE = "Muito Negativo"
    MIXED = "Misto"
    FRUSTRATED = "Frustrado"
    SATISFIED = "Satisfeito"

def analisar_detratores(df_nps: pd.DataFrame, dia: date) -> pd.DataFrame:
    df_detratores = df_nps[
        (df_nps["rating"] <= 6) &
        (df_nps["created_at"].dt.date == dia)
    ].copy()
    # Mantem as colunas esperadas mesmo quando nao ha detratores no dia
    if df_detratores.empty:
        df_detratores[["sentiment", "business_area", "explanation"]] = pd.DataFrame(columns=["sentiment", "business_area", "explanation"])
    else:
        df_detratores[["sentiment", "business_area", "explanation"]] = df_detratores["body"].apply(
            lambda x: pd.Series(analisar_comentario(x))
        )
    return df_detratores

def analisar_comentario(comentario: str) -> dict[str,str]:
    areas = [area.value for area in BusinessArea]
    sentiments = [sentiment.value for sentiment in Sentiment]

    prompt = f"""
Você é um assistente de análise de feedbacks de clientes. Dado o comentário abaixo, identifique:

1. O sentimento do cliente, escolhendo uma única opção entre: {", ".join(sentiments)}.
2. A área de negócios responsável por tratar o feedback, escolhendo uma única opção entre: {", ".join(areas)}.
3. Uma explicação breve e objetiva justificando a escolha do sentimento e da área, com base no conteúdo do comentário.

Comentário:
"{comentario}"

Responda exclusivamente com um objeto JSON válido, sem incluir blocos de código, explicações adicionais, títulos ou formatações markdown.

O formato da resposta deve ser exatamente este:
{{
  "sentiment": "...",
  "business_area": "...",
  "explanation": "..."
}}
"""
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2
        )
        resposta = response.choices[0].message.content
        return json.loads(resposta)
    except Exception as e:
        print(f"Erro ao analisar feedback: {e}")
        return {"sentiment": "ERRO", "business_area": "ERRO", "explanation": f"Erro ao analisar feedback: {e}"}

# @title Automação NPS Diária

dia_anterior = pd.to_datetime("2025-07-12").date()
# dia_anterior = (datetime.now() - timedelta(days=1)).date()

df_detratores = analisar_detratores(df_nps, dia_anterior)

# Pasta de saida para os alertas gerados
os.makedirs("alertas", exist_ok=True)

# Arquivo especifico para cada area responsavel
for area, grupo in df_detratores.groupby("business_area"):
    nome_arquivo = f"alertas/{area.lower().replace(' ', '_')}.csv"
    grupo.to_csv(nome_arquivo, index=False)
    print(f"Alerta gerado para área: {area} → {nome_arquivo}")

# Arquivo consolidado, usado como historico geral de alertas
df_detratores.to_csv("alertas/geral.csv", mode="a", index=False, header=not os.path.exists("alertas/geral.csv"))

# @title Resumo NPS Semanal
"""
Esta parte da automação consolida os feedbacks dos detratores dos últimos 7 dias,
permitindo a geração de um resumo semanal por área de negócio.

A rotina diaria alimenta a planilha alertas/geral.csv, que pode servir como base
para uma visao semanal de recorrencia por area e sentimento.
"""

hoje = pd.to_datetime("2025-07-13").date()
datas_da_semana = [hoje - timedelta(days=i) for i in range(7)]

df_resumo_semanal_detratores = pd.DataFrame()
for data in datas_da_semana:
    df_detratores = analisar_detratores(df_nps, data)
    df_resumo_semanal_detratores = pd.concat([df_resumo_semanal_detratores, df_detratores], ignore_index=True)
df_resumo_semanal_detratores.head()

import matplotlib.pyplot as plt

custom_colors = {
    "Muito Negativo": "#D32F2F",   # vermelho forte
    "Negativo": "#F44336",         # vermelho claro
    "Frustrado": "#FF9800",        # laranja
    "Misto": "#FFE082",            # amarelo claro
    "Neutro": "#BDBDBD",           # cinza claro
    "Satisfeito": "#64DDE1",       # azul claro
    "Positivo": "#0074B7",         # azul medio
    "Muito Positivo": "#0051A2",   # azul escuro
}

df = pd.crosstab(
    df_resumo_semanal_detratores["business_area"],
    df_resumo_semanal_detratores["sentiment"]
)

# Cores aplicadas de acordo com os sentimentos presentes no periodo
colors = [custom_colors[sent] for sent in df.columns]

# Grafico de distribuicao de sentimentos por area
ax = df.plot(kind="barh", stacked=True, figsize=(10, 6), color=colors)

plt.title("Distribuição de Sentimentos dos Detratores por Área de Negócio (Últimos 7 dias)")
plt.xlabel("Total de Feedbacks")
plt.ylabel("Área de Negócio")
plt.legend(title="Sentimento", bbox_to_anchor=(1.05, 1), loc="upper left")
plt.grid(axis="x", linestyle="--", alpha=0.3)

# Rotulos de quantidade em cada segmento da barra
for i, (index, row) in enumerate(df.iterrows()):
    cumulative = 0
    for j, value in enumerate(row):
        if value > 0:
            ax.text(
                cumulative + value / 2,
                i,
                str(int(value)),
                va='center',
                ha='center',
                fontsize=8,
                color='white' if j <= 1 else 'black'
            )
            cumulative += value

plt.tight_layout()
plt.show()

"""# Parte II

## Processos e Automação

Pedidos com itens indisponiveis costumam gerar atraso, aumento de contatos no
atendimento e piora da experiencia do cliente. Quando esses pedidos nao sao
identificados rapidamente, o time de atendimento perde a chance de agir de forma
proativa.

Esta segunda parte automatiza a identificacao de pedidos travados e prepara uma
mensagem de contato para que o agente consiga oferecer alternativas ao cliente:
aguardar reposicao, trocar por outro produto ou cancelar e solicitar reembolso.

O envio e mantido como etapa assistida pelo agente, preservando a revisao humana
antes do contato final.

##### **Solução**
O processo tem como objetivo automatizar a identificacao de pedidos travados, ou
seja, pedidos que contem itens atualmente indisponiveis no estoque, e auxiliar o
agente de atendimento no contato proativo com o cliente.

1. Identificacao de itens bloqueados: a automacao cruza os dados dos pedidos com
o estoque atual e os dados dos clientes. Sao considerados travados os pedidos com
itens que estao com quantidade disponivel igual a 0 ou sem registro de estoque.
2. Geracao da mensagem personalizada: para cada pedido travado, e criada uma
mensagem direcionada ao cliente com as alternativas disponiveis.
3. Encaminhamento para acao do agente: as mensagens ficam disponiveis para uso
no canal adequado, como e-mail, WhatsApp, CRM ou ferramenta interna.
"""

# @title Carregamento dos dados

# Detalhes dos itens presentes em cada pedido
df_detalhe_pedidos = carregar_df("https://docs.google.com/spreadsheets/d/...")
df_detalhe_pedidos = df_detalhe_pedidos.rename(columns={
    "Pedido": "order_code",
    "Detalhe do pedido": "product",
})
df_detalhe_pedidos = df_detalhe_pedidos.astype({
    "order_code": "string",
    "product": "string",
})
df_detalhe_pedidos["product"] = df_detalhe_pedidos["product"].str.strip()

# Estoque atual por produto
df_estoque = carregar_df("https://docs.google.com/spreadsheets/d/...")
df_estoque = df_estoque.rename(columns={
    "Produtos": "product",
    "Estoque": "amount_available",
})
df_estoque = df_estoque.astype({
    "product": "string",
    "amount_available": "int",
})
df_estoque["product"] = df_estoque["product"].str.strip()

# Dados de contato dos clientes por pedido
df_clientes = carregar_df("https://docs.google.com/spreadsheets/d/...")
df_clientes = df_clientes.rename(columns={
    "Nome do Cliente": "customer_name",
    "Telefone": "phone_number",
    "E-mail": "email",
    "Código do Pedido": "order_code",
    "Data do Pedido": "ordered_at",
})
df_clientes = df_clientes.astype({
    "customer_name": "string",
    "phone_number": "string",
    "email": "string",
    "order_code": "string",
    "ordered_at": "datetime64[ns]",
})

# @title Utilitários

def gerar_mensagem(row: pd.Series) -> str:
    return f"""Olá {row['customer_name']}, identificamos que seu pedido #{row['order_code']} contém o item "{row['product']}", que está temporariamente indisponível no momento.

Gostaríamos de saber qual alternativa você prefere:
1. Aguardar reposição
2. Trocar por outro item
3. Cancelar o pedido e solicitar reembolso

Por favor, responda com a opção desejada. Estamos aqui para ajudar!"""

def mandar_mensagem(row: pd.Series) -> None:
    print(f"Enviando mensagem para: {row['customer_name']} <{row['email']}>")
    print("-" * 50)
    print(row["mensagem_cliente"])
    print("=" * 80)

# @title Pedidos Travados
df_pedidos_travados = pd.merge(df_detalhe_pedidos, df_estoque, how="left", on="product")
df_pedidos_travados = pd.merge(df_pedidos_travados, df_clientes, how="inner", on="order_code")

df_pedidos_travados = df_pedidos_travados[
    df_pedidos_travados["amount_available"].isna() |
    (df_pedidos_travados["amount_available"] == 0)
]
df_pedidos_travados["mensagem_cliente"] = df_pedidos_travados.apply(gerar_mensagem, axis=1)
df_pedidos_travados.head(3)

# @title Envio de Mensagens

# Exemplo de acionamento das primeiras mensagens geradas
for _, row in df_pedidos_travados.head(3).iterrows():
    mandar_mensagem(row)
