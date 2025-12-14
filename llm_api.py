import os
os.kill(os.getpid(),9)

import os3; os.environ["XAI_API_KEY"] = "API_KEY"

from openai import OpenAI
import os
import pandas as pd

XAI_API_KEY = os.getenv("XAI_API_KEY")

client = OpenAI(
    api_key=XAI_API_KEY,
    base_url="https://api.x.ai/v1",
)

def carregar_atividades_csv(caminho_csv, delimiter=','):
    df = pd.read_csv(caminho_csv)'
    atividades = df['Denominação'].tolist()
    return atividades

caminho_csv = "/content/classes.csv"

atividades = carregar_atividades_csv(caminho_csv)

atividades_texto = "\n".join(atividades)


completion = client.chat.completions.create(
    model="grok-beta",
    messages= [
    {
        "role": "system",
        "content": "You are an assistant specialized in analyzing ammonia and hydrogen consumption in economic activities in Brazil."
    },
    {
        "role": "user",
        "content": f"List the 100 Classes on this list that have the greatest potential for consumption of ammonia and hydrogen in Brazil, taking into account the use of ammonia in the production of chemical inputs and as a transport vector for hydrogen, a source of clean energy, based on the following activities:\n{atividades_texto}"
    }
],
    temperature=0.5,
    max_tokens=1024,
    top_p=1,
    stop=None,
    stream=False,
)

print(completion.choices[0].message)

"""# **Lista das 100 Classes com maior potencial de consumo**"""

lista = completion.choices[0].message

print(lista)

"""# **Visualização da lista gerada**"""

import pandas as pd
import re

class ChatCompletionMessage:
    def __init__(self, content):
        self.content = content

conteudo_bruto = lista.content.replace("\\n", "\n")

itens = re.findall(r"\d+\.\s\*\*(.*?)\*\*\s-\s(.*)", conteudo_bruto)

df = pd.DataFrame(itens, columns=["Atividade Econômica", "Descrição"])

df.head(50)

"""# **Download da lista**"""

import pandas as pd
import re

class ChatCompletionMessage:
    def __init__(self, content):
        self.content = content

conteudo_bruto = lista.content.replace("\\n", "\n")

itens = re.findall(r"\d+\.\s\*\*(.*?)\*\*\s-\s(.*)", conteudo_bruto)

df = pd.DataFrame(itens, columns=["Atividade Econômica", "Descrição"])

df.to_csv("classes_finais.csv", index=False)

from google.colab import files
files.download("classes_finais.csv")

"""# **Lista das 100 Classes**"""

from tabulate import tabulate
import pandas as pd

caminho = "/content/classes_finais.csv"

tabela = pd.read_csv(caminho, delimiter=';')

colunas = ["Classe", " Denominação"]
print(tabulate(tabela[colunas].head(100), headers='keys', tablefmt='fancy_grid'))