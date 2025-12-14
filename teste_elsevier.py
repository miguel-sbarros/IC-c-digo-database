import requests

ELSEVIER_API_KEY = "6d78062747a4635508ecc91c203ae03c"

def listar_artigos_com_links(termo_busca):
    base_url = "https://api.elsevier.com/content/search/scopus"
    
    headers = {
        "X-ELS-APIKey": ELSEVIER_API_KEY,
        "Accept": "application/json"
    }
    
    params = {
        "query": termo_busca,
        "count": 5,           # Quantos artigos quer ver?
        "sort": "date",       # Mais recentes
        "view": "STANDARD"    # Traz o DOI e o Abstract
    }
    
    print(f"🔎 Pesquisando: {termo_busca}...\n")
    
    try:
        response = requests.get(base_url, headers=headers, params=params)
        dados = response.json()
        
        artigos = dados.get('search-results', {}).get('entry', [])
        
        if not artigos:
            print("Nenhum artigo encontrado.")
            return

        print(f"{'='*10} RESULTADOS ENCONTRADOS {'='*10}\n")
        
        for i, art in enumerate(artigos):
            titulo = art.get('dc:title', 'Sem Título')
            # AQUI ESTÁ O SEGREDINHO: O campo é 'prism:doi'
            doi = art.get('prism:doi') 
            
            print(f"📄 {i+1}. {titulo}")
            
            if doi:
                link = f"https://doi.org/{doi}"
                print(f"   🔗 DOI: {doi}")
                print(f"   🌐 Link Direto: {link}")
            else:
                print("   ⚠️ DOI não disponível para este item.")
            
            print("-" * 40)
            
    except Exception as e:
        print(f"Erro: {e}")

# --- TESTE ---
if __name__ == "__main__":
    # Testando com seu tema
    listar_artigos_com_links('"Ammonia" AND "Optimization" AND "Surrogate Model"' )