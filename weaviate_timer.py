import os
import time  
import weaviate
import weaviate.classes.config as wvc
import google.generativeai as genai
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

# --- CONFIGURAÇÕES ---
GOOGLE_API_KEY = "SUA_CHAVE_AIza_AQUI"  # Cole sua chave novamente aqui
PASTA_PDFS = "papers_amonia_otimizacao"
NOME_COLECAO = "PapersAmonia"

genai.configure(api_key=GOOGLE_API_KEY)

def gerar_embedding_com_retry(texto):
    """
    Tenta gerar o vetor. Se der erro de cota (429), espera e tenta de novo.
    """
    tentativas = 0
    max_tentativas = 5
    
    while tentativas < max_tentativas:
        try:
            resultado = genai.embed_content(
                model="models/embedding-001",
                content=texto,
                task_type="retrieval_document"
            )
            return resultado['embedding']
            
        except Exception as e:
            erro_str = str(e)
            if "429" in erro_str:
                # Se for erro de velocidade, esperamos um tempo progressivo (10s, 20s, 40s...)
                tempo_espera = 10 * (2 ** tentativas)
                print(f"   ⏳ Cota excedida (429). O Google pediu calma. Esperando {tempo_espera} segundos...")
                time.sleep(tempo_espera)
                tentativas += 1
            else:
                # Se for outro erro (ex: texto inválido), desistimos desse pedaço
                print(f"   ⚠️ Erro irrecuperável no embedding: {e}")
                return None
                
    print("   ❌ Falha: Desistindo deste trecho após várias tentativas.")
    return None

def processar_e_salvar():
    print("🚀 INICIANDO INGESTÃO DE DADOS (COM PROTEÇÃO ANTI-ERRO)...")
    
    # Adicionamos variáveis de ambiente para o Weaviate ignorar o aviso de disco cheio
    os.environ["LIMIT_RESOURCES"] = "true"
    os.environ["DISK_USE_WARNING_PERCENTAGE"] = "90"
    os.environ["DISK_USE_READONLY_PERCENTAGE"] = "95"

    client = weaviate.connect_to_embedded(
        persistence_data_path="./dados_weaviate_amonia",
        environment_variables={
            "ENABLE_MODULES": "text2vec-contextionary" # Configuração padrão para evitar avisos
        }
    )

    try:
        # Cria a coleção se não existir
        if not client.collections.exists(NOME_COLECAO):
            client.collections.create(
                name=NOME_COLECAO,
                properties=[
                    wvc.Property(name="texto", data_type=wvc.DataType.TEXT),
                    wvc.Property(name="fonte", data_type=wvc.DataType.TEXT),
                    wvc.Property(name="pagina", data_type=wvc.DataType.INT),
                ]
            )
        
        papers_collection = client.collections.get(NOME_COLECAO)

        if not os.path.exists(PASTA_PDFS):
            print("❌ Pasta não encontrada.")
            return

        arquivos_pdf = [f for f in os.listdir(PASTA_PDFS) if f.endswith(".pdf")]
        
        # Configuração de corte de texto
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

        print(f"📚 Processando {len(arquivos_pdf)} arquivos...")

        for arquivo in arquivos_pdf:
            caminho = os.path.join(PASTA_PDFS, arquivo)
            print(f"   📖 Lendo: {arquivo}")
            
            try:
                reader = PdfReader(caminho)
                objetos_para_inserir = []

                for i, page in enumerate(reader.pages):
                    texto = page.extract_text()
                    if texto:
                        chunks = text_splitter.split_text(texto)
                        
                        for chunk in chunks:
                            # Chama a nova função com proteção de Retry
                            vetor = gerar_embedding_com_retry(chunk)
                            
                            if vetor:
                                obj = wvc.DataObject(
                                    properties={
                                        "texto": chunk,
                                        "fonte": arquivo,
                                        "pagina": i + 1
                                    },
                                    vector=vetor
                                )
                                objetos_para_inserir.append(obj)
                                
                                # Pausa preventiva pequena para não bater no teto da API
                                time.sleep(1) 

                # Salva no banco
                if objetos_para_inserir:
                    papers_collection.data.insert_many(objetos_para_inserir)
                    print(f"      ✅ Salvos {len(objetos_para_inserir)} trechos.")
                    
            except Exception as e:
                print(f"   ❌ Erro no arquivo {arquivo}: {e}")

        print("\n🎉 SUCESSO COMPLETO!")

    finally:
        client.close()

if __name__ == "__main__":
    processar_e_salvar()