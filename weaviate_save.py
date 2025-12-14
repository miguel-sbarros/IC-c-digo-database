import os
import weaviate
import weaviate.classes.config as wvc
import google.generativeai as genai
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# --- CONFIGURAÇÕES ---
GOOGLE_API_KEY = "AIzaSyD6HsC1_3k7bV7btglaHcsJXOl4RaWIswg" 

PASTA_PDFS = "papers_amonia_otimizacao"
NOME_COLECAO = "PapersAmonia"

# Configura o cliente do Google
genai.configure(api_key=GOOGLE_API_KEY)

def gerar_embedding(texto):
    """
    Transforma texto em números (vetor) usando o modelo do Google.
    Retorna uma lista de floats ou None se der erro.
    """
    try:
        resultado = genai.embed_content(
            model="models/embedding-001",
            content=texto,
            task_type="retrieval_document"
        )
        return resultado['embedding']
    except Exception as e:
        print(f" Erro ao gerar embedding: {e}")
        return None

def processar_e_salvar():
    print(" INICIANDO INGESTÃO DE DADOS...")
    
    # 1. Conectar ao Weaviate (Modo Embedded - sem Docker)
    print(" Conectando ao Weaviate local...")
    client = weaviate.connect_to_embedded(
        version="1.27.0",
        persistence_data_path="./dados_weaviate_amonia" # Onde os dados ficam salvos
    )

    try:
        # 2. Preparar a Tabela (Coleção)
        # Se ela não existir, criamos.
        if not client.collections.exists(NOME_COLECAO):
            print(f"Criando nova coleção: {NOME_COLECAO}")
            client.collections.create(
                name=NOME_COLECAO,
                properties=[
                    wvc.Property(name="texto", data_type=wvc.DataType.TEXT),
                    wvc.Property(name="fonte", data_type=wvc.DataType.TEXT),
                    wvc.Property(name="pagina", data_type=wvc.DataType.INT),
                ]
                # Nota: Não configuramos 'vectorizer_config' porque nós
                # vamos inserir os vetores manualmente (mais controle/barato).
            )
        else:
            print(f"Usando coleção existente: {NOME_COLECAO}")

        papers_collection = client.collections.get(NOME_COLECAO)

        # 3. Ler e Processar PDFs
        if not os.path.exists(PASTA_PDFS):
            print(f"Pasta '{PASTA_PDFS}' não encontrada.")
            return

        arquivos_pdf = [f for f in os.listdir(PASTA_PDFS) if f.endswith(".pdf")]
        if not arquivos_pdf:
            print(" Nenhum PDF encontrado na pasta.")
            return

        # Configuramos o "cortador" de texto
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,   # Tamanho de cada pedaço
            chunk_overlap=200  # Sobreposição para manter contexto
        )

        print(f"Encontrados {len(arquivos_pdf)} PDFs. Processando...")

        for arquivo in arquivos_pdf:
            caminho_arquivo = os.path.join(PASTA_PDFS, arquivo)
            print(f"   📖 Lendo: {arquivo}")
            
            try:
                reader = PdfReader(caminho_arquivo)
                objetos_para_inserir = []

                # Itera por cada página do PDF
                for i, page in enumerate(reader.pages):
                    texto_pagina = page.extract_text()
                    
                    if texto_pagina:
                        # Corta o texto da página em pedaços (chunks)
                        chunks = text_splitter.split_text(texto_pagina)
                        
                        for chunk in chunks:
                            # A) Gera o vetor (Embedding)
                            vetor = gerar_embedding(chunk)
                            
                            if vetor:
                                # B) Prepara o pacote de dados
                                objeto = wvc.DataObject(
                                    properties={
                                        "texto": chunk,
                                        "fonte": arquivo,
                                        "pagina": i + 1
                                    },
                                    vector=vetor  # Inserimos o vetor explicitamente
                                )
                                objetos_para_inserir.append(objeto)

                # C) Salva tudo no banco de uma vez (Batch Insert)
                if objetos_para_inserir:
                    resultado = papers_collection.data.insert_many(objetos_para_inserir)
                    if resultado.has_errors:
                        print(f"      ❌ Erro ao salvar alguns trechos: {resultado.errors}")
                    else:
                        print(f"      ✅ Salvos {len(objetos_para_inserir)} fragmentos no banco.")
                        
            except Exception as e:
                print(f"   ❌ Erro ao ler arquivo {arquivo}: {e}")

        print("\n🎉 SUCESSO! Todos os dados foram vetorizados e armazenados.")
        print("Agora você pode rodar o script de chat!")

    finally:
        client.close()

if __name__ == "__main__":
    processar_e_salvar()