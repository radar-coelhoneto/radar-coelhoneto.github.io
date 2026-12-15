import io
import json
import os
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse
import pdfplumber
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://cmcoelhoneto.ma.gov.br"
TRANSPARENCIA_URL = f"{BASE_URL}/transparencia/"
FOTOS_DIR = "fotos"

HEADERS = {
    "User-Agent": "RadarCoelhoNetoBot/1.0 (Portal Independente de Transparencia Legislativa)"
}

# Lista oficial dos 13 vereadores mapeados no portal de Coelho Neto (Legislatura 2025-2028)
VEREADORES_OFICIAIS = [
    {"id": "cristiane-santos", "nome": "Cristiane Santos", "cargo": "Vereadora", "aliases": ["CRISTIANE SANTOS", "CRISTIANE"]},
    {"id": "estefane-internet", "nome": "Estefane da Internet", "cargo": "Vereadora", "aliases": ["ESTEFANE DA INTERNET", "ESTEFANE"]},
    {"id": "ivonete-brito", "nome": "Ivonete Brito", "cargo": "Procuradora da Mulher", "aliases": ["IVONETE BRITO", "IVONETE"]},
    {"id": "junior-santos", "nome": "Júnior Santos", "cargo": "Presidente da Câmara", "aliases": ["JÚNIOR SANTOS", "JUNIOR SANTOS"]},
    {"id": "josyelton-aguiar", "nome": "Josyelton Aguiar", "cargo": "Vereador", "aliases": ["JOSYELTON AGUIAR", "JOSYELTON"]},
    {"id": "marcos-tourinho", "nome": "Marcos Tourinho", "cargo": "Vereador", "aliases": ["MARCOS TOURINHO"]},
    {"id": "nailson-silva", "nome": "Nailson Silva", "cargo": "Ouvidor", "aliases": ["NAILSON SILVA", "NAILSON"]},
    {"id": "paulo-cigano", "nome": "Paulo Cigano", "cargo": "Vereador", "aliases": ["PAULO CIGANO"]},
    {"id": "rafael-cruz", "nome": "Rafael Cruz", "cargo": "Corregedor", "aliases": ["RAFAEL CRUZ"]},
    {"id": "ricardo-chaves", "nome": "Dr. Ricardo Chaves", "cargo": "Vereador", "aliases": ["DR. RICARDO CHAVES", "RICARDO CHAVES"]},
    {"id": "samuel-aragao", "nome": "Samuel Aragão", "cargo": "Vereador", "aliases": ["SAMUEL ARAGÃO", "SAMUEL ARAGAO"]},
    {"id": "val-filho", "nome": "Dr. Val Filho", "cargo": "Vereador", "aliases": ["DR. VAL FILHO", "VAL FILHO"]},
    {"id": "william-w3", "nome": "William W3", "cargo": "Vereador", "aliases": ["WILLIAM W3", "WILLIAM"]}
]

BAIRROS_COELHO_NETO = [
    "Centro", "Sarney", "Quiabos", "Mutirão", "Olho D'Água",
    "Anil", "Santana", "Bairro Novo", "Parque Amazonas", "Subestação",
    "Cajueiro", "Bela Vista", "Bom Sucesso", "São Judas", "Vila Nova"
]

CATEGORIAS_KEYWORDS = {
    "Asfalto e buracos": ["asfalto", "pavimentação", "tapa-buraco", "buraco", "calçamento", "bloquete", "piçarra"],
    "Limpeza e poda": ["limpeza", "poda", "capina", "entulho", "lixo", "galeria", "roço"],
    "Iluminação pública": ["iluminação", "lâmpada", "poste", "luminária", "braço de luz", "escuro"],
    "Trânsito": ["trânsito", "lombada", "quebra-molas", "sinalização", "semáforo", "faixa de pedestre"],
    "Água e esgoto": ["água", "esgoto", "saneamento", "bueiro", "drenagem", "alagamento", "poço"],
    "Saúde": ["saúde", "ubs", "posto de saúde", "ambulância", "médico", "medicamento", "upa", "hospital"]
}


def baixar_imagem_local(v_id: str, url_img: str) -> str:
    """Baixa a imagem oficial para a pasta local fotos/ evitando bloqueios de hotlink."""
    os.makedirs(FOTOS_DIR, exist_ok=True)
    try:
        resp = requests.get(url_img, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        ext = os.path.splitext(urlparse(url_img).path)[1].lower()
        if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
            ext = ".jpg"
        caminho_relativo = f"{FOTOS_DIR}/{v_id}{ext}"
        with open(caminho_relativo, "wb") as f:
            f.write(resp.content)
        return caminho_relativo
    except Exception as e:
        print(f"[AVISO] Falha ao baixar foto local de {v_id}: {e}")
        return url_img


def coletar_fotos_vereadores(soup_home: BeautifulSoup) -> dict:
    """Acessa a página individual de cada vereador no menu do portal, baixa e mapeia a foto oficial."""
    fotos = {}
    links_vereadores = {}

    # 1. Mapeia os links individuais de cada vereador na página inicial
    for a in soup_home.find_all("a", href=True):
        texto_link = a.get_text(strip=True).upper()
        href = urljoin(BASE_URL, a["href"])
        for v in VEREADORES_OFICIAIS:
            if any(alias == texto_link or alias in texto_link for alias in v["aliases"]):
                if "cmcoelhoneto.ma.gov.br" in href and href.rstrip("/") != BASE_URL.rstrip("/"):
                    links_vereadores[v["id"]] = href

    # 2. Acessa cada página individual e busca a foto principal do parlamentar
    for v_id, url_perfil in links_vereadores.items():
        try:
            resp = requests.get(url_perfil, headers=HEADERS, timeout=15)
            soup_perfil = BeautifulSoup(resp.text, "html.parser")

            conteudo = soup_perfil.find(["article", "main"]) or soup_perfil
            for img in conteudo.find_all("img", src=True):
                src = urljoin(BASE_URL, img["src"])
                if any(ignorar in src.lower() for ignorar in ["logo", "icon", "banner", "vlibras", "acessibilidade", "avatar"]):
                    continue
                if any(ext in src.lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                    fotos[v_id] = baixar_imagem_local(v_id, src)
                    break
            time.sleep(0.3)
        except Exception as e:
            print(f"[AVISO] Erro ao buscar foto em {url_perfil}: {e}")

    return fotos


def classificar_tipo_proposicao(texto: str) -> str:
    t = texto.lower()
    if any(p in t for p in ["moção de aplauso", "moção de pesar", "título de cidadão", "comenda", "parabeniza"]):
        return "homenagem"
    if any(p in t for p in ["projeto de lei", "pl nº", "institui", "dispõe sobre a criação", "obriga"]):
        return "lei"
    if any(p in t for p in ["requerimento", "solicita informações", "convocação", "prestação de contas"]):
        return "cobranca"
    if any(p in t for p in ["indicação", "indica ao poder executivo", "solicita ao prefeito", "providências"]):
        return "bairro"
    return "outros"


def detectar_tema(texto: str) -> str:
    t = texto.lower()
    for tema, palavras in CATEGORIAS_KEYWORDS.items():
        if any(p in t for p in palavras):
            return tema
    return "Infraestrutura e Serviços"


def detectar_bairro(texto: str) -> str:
    for bairro in BAIRROS_COELHO_NETO:
        if re.search(rf"\b{re.escape(bairro)}\b", texto, re.IGNORECASE):
            return bairro
    return "Geral / Zona Rural"


def detectar_autor(texto: str) -> str:
    t_upper = texto.upper()
    for v in VEREADORES_OFICIAIS:
        for alias in v["aliases"]:
            if alias in t_upper:
                return v["nome"]
    return "Mesa Diretora / Coletivo"


def extrair_texto_pdf(url_pdf: str) -> str:
    try:
        resp = requests.get(url_pdf, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        texto_completo = []
        with pdfplumber.open(io.BytesIO(resp.content)) as pdf:
            for page in pdf.pages[:15]:
                txt = page.extract_text()
                if txt:
                    texto_completo.append(txt)
        return "\n".join(texto_completo)
    except Exception as e:
        print(f"[ERRO PDF] {url_pdf}: {e}")
        return ""


def mapear_links_transparencia() -> dict:
    """Coleta os links das seções legislativas no portal da transparência."""
    resp = requests.get(TRANSPARENCIA_URL, headers=HEADERS, timeout=15)
    soup = BeautifulSoup(resp.text, "html.parser")
    rotas = {}

    alvos = [
        "Indicações Legislativas",
        "Projetos de Lei",
        "Frequência Mensal",
        "Votação Nominal",
        "Atas das Sessões",
        "Folha de Pagamentos"
    ]

    for a in soup.find_all("a", href=True):
        titulo = a.get_text(strip=True)
        for alvo in alvos:
            if alvo.lower() in titulo.lower():
                rotas[alvo] = urljoin(BASE_URL, a["href"])

    return rotas


def executar_coleta():
    print("Iniciando coleta de dados da Câmara de Coelho Neto...")
    os.makedirs(FOTOS_DIR, exist_ok=True)
    gitkeep_path = os.path.join(FOTOS_DIR, ".gitkeep")
    if not os.path.exists(gitkeep_path):
        open(gitkeep_path, "a").close()

    # Coleta fotos oficiais nas páginas individuais dos vereadores
    fotos_vereadores = {}
    try:
        resp_home = requests.get(BASE_URL, headers=HEADERS, timeout=15)
        soup_home = BeautifulSoup(resp_home.text, "html.parser")
        fotos_vereadores = coletar_fotos_vereadores(soup_home)
        print(f"Fotos mapeadas e salvas: {len(fotos_vereadores)} de {len(VEREADORES_OFICIAIS)}")
    except Exception as e:
        print(f"[AVISO] Não foi possível extrair fotos dos vereadores: {e}")

    rotas = mapear_links_transparencia()
    print("Rotas encontradas:", rotas)

    propostas_coletadas = []

    for secao in ["Indicações Legislativas", "Projetos de Lei"]:
        url_secao = rotas.get(secao)
        if not url_secao:
            continue

        try:
            resp = requests.get(url_secao, headers=HEADERS, timeout=15)
            soup = BeautifulSoup(resp.text, "html.parser")
        except Exception as e:
            print(f"[ERRO SEÇÃO] {secao}: {e}")
            continue

        for link in soup.find_all("a", href=True):
            href = urljoin(BASE_URL, link["href"])
            titulo = link.get_text(strip=True)

            if href.lower().endswith(".pdf") and len(titulo) > 5:
                print(f"Lendo documento: {titulo}")
                conteudo = extrair_texto_pdf(href)
                texto_analise = f"{titulo}\n{conteudo[:2000]}"

                propostas_coletadas.append({
                    "titulo": titulo,
                    "autor": detectar_autor(texto_analise),
                    "tipo": classificar_tipo_proposicao(texto_analise),
                    "tema": detectar_tema(texto_analise),
                    "bairro": detectar_bairro(texto_analise),
                    "url_oficial": href,
                    "data_coleta": datetime.now().strftime("%Y-%m-%d")
                })
                time.sleep(0.5)

    vereadores_enriquecidos = []
    for v in VEREADORES_OFICIAIS:
        item = dict(v)
        item["foto"] = fotos_vereadores.get(v["id"], "")
        vereadores_enriquecidos.append(item)

    resultado = {
        "ultima_atualizacao": datetime.now().strftime("%d/%m/%Y às %H:%M"),
        "fonte": BASE_URL,
        "rotas_mapeadas": rotas,
        "vereadores": vereadores_enriquecidos,
        "total_propostas": len(propostas_coletadas),
        "propostas": propostas_coletadas
    }

    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    print(f"Coleta concluída! {len(propostas_coletadas)} registros salvos em dados.json.")


if __name__ == "__main__":
    executar_coleta()
