import requests
import os
import time


ELSEVIER_API_KEY = "6d78062747a4635508ecc91c203ae03c"


PASTA_DOWNLOAD = "papers_amonia_otimizacao"

# Cria a pasta se ela não existir
if not os.path.exists(PASTA_DOWNLOAD):
    os.makedirs(PASTA_DOWNLOAD)

def limpar_nome_arquivo(titulo):
    """Remove caracteres proibidos para nomes de arquivos."""
    return "".join([c for c in titulo if c.isalnum() or c in (' ', '-', '_')]).strip()

def baixar_pdf(doi, titulo):
    url = f"https://api.elsevier.com/content/article/doi/{doi}"
    
    # --- A MÁGICA ESTÁ AQUI (HEADERS ATUALIZADOS) ---
    headers = {
        "X-ELS-APIKey": ELSEVIER_API_KEY,
        "Accept": "application/pdf",
        # Fingimos ser um navegador Chrome no Windows para evitar bloqueios de bot
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    # Adicionamos parâmetros para forçar a versão completa
    params = {
        "view": "FULL" 
    }
    
    nome_arquivo = limpar_nome_arquivo(titulo)
    caminho_final = os.path.join(PASTA_DOWNLOAD, f"{nome_arquivo}.pdf")
    
    if os.path.exists(caminho_final):
        print(f"   ⚠️ Arquivo já existe: {nome_arquivo}.pdf")
        return

    print(f"   ⬇️ Baixando PDF (Modo Stealth)...")
    
    try:
        response = requests.get(url, headers=headers, params=params, stream=True)
        
        if response.status_code == 200:
            # Verifica se o arquivo é muito pequeno (menos de 50KB geralmente é erro ou só 1 página)
            tamanho_total = int(response.headers.get('content-length', 0))
            
            with open(caminho_final, 'wb') as f:
                for chunk in response.iter_content(chunk_size=1024):
                    f.write(chunk)
            
            # Alerta se baixou algo suspeito (muito leve)
            if os.path.getsize(caminho_final) < 50000: # 50KB
                print(f"   ⚠️ ALERTA: O arquivo baixado é muito pequeno ({os.path.getsize(caminho_final)} bytes). Pode ser apenas o resumo.")
            else:
                print(f"   ✅ Sucesso! Salvo em '{PASTA_DOWNLOAD}'")
        
        elif response.status_code == 404:
            print("   ❌ Erro 404: Artigo não disponível na assinatura.")
        elif response.status_code == 401:
            print("   🚫 Erro 401: Acesso negado. VPN ativa?")
        else:
            print(f"   ⚠️ Falha (Código {response.status_code})")
            
    except Exception as e:
        print(f"   ❌ Erro de conexão: {e}")

def buscar_e_baixar_artigos(termo_busca):
    base_url = "https://api.elsevier.com/content/search/scopus"
    
    headers = {
        "X-ELS-APIKey": ELSEVIER_API_KEY,
        "Accept": "application/json"
    }
    
    params = {
        "query": termo_busca,
        "count": 5,           # Tenta baixar os 5 primeiros
        "sort": "date",       # Mais recentes
        "view": "STANDARD"
    }
    
    print(f"🔎 Pesquisando e Baixando: {termo_busca}...\n")
    
    try:
        response = requests.get(base_url, headers=headers, params=params)
        
        if response.status_code != 200:
            print(f"Erro na busca: {response.status_code}")
            return

        dados = response.json()
        artigos = dados.get('search-results', {}).get('entry', [])
        
        if not artigos:
            print("Nenhum artigo encontrado.")
            return

        print(f"{'='*10} INICIANDO DOWNLOADS ({len(artigos)} artigos) {'='*10}\n")
        
        for i, art in enumerate(artigos):
            titulo = art.get('dc:title', 'Sem Título')
            doi = art.get('prism:doi')
            
            print(f"📄 {i+1}. {titulo}")
            
            if doi:
                baixar_pdf(doi, titulo)
                # Pausa de cortesia para não sobrecarregar a API
                time.sleep(2) 
            else:
                print("   ⚠️ Pulei: Artigo sem DOI.")
            
            print("-" * 40)
            
    except Exception as e:
        print(f"Erro Geral: {e}")

# --- EXECUÇÃO ---
if __name__ == "__main__":
    # Sua query atualizada
    TERMO = '"Ammonia" AND "Optimization"'
    buscar_e_baixar_artigos(TERMO)