"""
Cliente do endpoint oficial de busca do Chaves na Mão para agentes de IA
(documentado em https://www.chavesnamao.com.br/llms.txt):

    GET https://www.chavesnamao.com.br/.well-known/search?q={query em texto livre}

A resposta vem em Markdown, cada anúncio separado por "---" e com campos
em bullet points (URL, Preço, Local, Tipo, Características). Este módulo
só cuida de montar a query, chamar o endpoint e transformar esse Markdown
em dicts Python — nada de scraping de HTML.

IMPORTANTE: testamos e o filtro de preço embutido na busca em linguagem
natural NÃO é confiável (pedimos "até 2000 reais" e vieram anúncios de até
R$ 10.400). Por isso `preco` é sempre extraído e o filtro de orçamento deve
ser aplicado pelo CHAMADOR desta função (ver tasks.py), nunca confiando
que a API já filtrou.
"""
import re
from urllib.parse import quote

import requests

ENDPOINT = "https://www.chavesnamao.com.br/.well-known/search"


def montar_query(perfil: dict) -> str:
    """Monta uma frase em linguagem natural a partir do perfil salvo no banco,
    no mesmo estilo que testamos manualmente."""
    modalidade = "para alugar" if perfil.get("modalidade") == "aluguel" else "à venda"
    tipo = perfil.get("tipo_imovel") or "imóvel"
    cidades = perfil.get("cidades") or []
    local = cidades[0] if cidades else ""

    partes = [f"{tipo} {modalidade}"]
    if local:
        # A busca da API só retorna resultados quando a cidade vem
        # acompanhada da sigla do estado (testado empiricamente: "Ilhabela"
        # sozinho zera, "Ilhabela SP" funciona) — por isso o estado é campo
        # obrigatório no onboarding (ver database.CAMPOS_OBRIGATORIOS).
        if perfil.get("estado"):
            partes.append(f"em {local} {perfil['estado']}")
        else:
            partes.append(f"em {local}")
    if perfil.get("orcamento_max"):
        partes.append(f"até {int(perfil['orcamento_max'])} reais")
    requisitos = perfil.get("requisitos") or []
    if requisitos:
        partes.append("com " + ", ".join(requisitos))

    return " ".join(partes)


def _parse_preco(texto: str) -> float | None:
    """'R$ 3.500/mês' -> 3500.0 ; 'Consulte valores' -> None"""
    match = re.search(r"R\$\s*([\d.,]+)", texto)
    if not match:
        return None
    valor = match.group(1).replace(".", "").replace(",", ".")
    try:
        return float(valor)
    except ValueError:
        return None


def _parse_caracteristicas(texto: str) -> dict:
    """'3 quartos · 2 banheiros · 1 vaga · 74 m²' -> dict com cada número."""
    resultado = {"quartos": None, "banheiros": None, "vagas": None, "area_m2": None}
    for pedaco in texto.split("·"):
        pedaco = pedaco.strip()
        numero_match = re.search(r"(\d+)", pedaco)
        if not numero_match:
            continue
        numero = int(numero_match.group(1))
        if "quarto" in pedaco:
            resultado["quartos"] = numero
        elif "banheiro" in pedaco:
            resultado["banheiros"] = numero
        elif "vaga" in pedaco:
            resultado["vagas"] = numero
        elif "m²" in pedaco or "m2" in pedaco:
            resultado["area_m2"] = numero
    return resultado


def _extrair_listing_id(url: str) -> str:
    """Pega o 'id-45894001' do final da URL do anúncio, usado como chave de
    deduplicação em database.listing_ja_visto / marcar_listing_visto."""
    match = re.search(r"id-(\d+)", url)
    return match.group(1) if match else url


def _parse_resposta(markdown: str) -> list[dict]:
    blocos = markdown.split("\n---\n")
    anuncios = []
    for bloco in blocos[1:]:  # bloco[0] é o cabeçalho (contagem, filtros etc.)
        bloco = bloco.strip()
        if not bloco:
            continue

        titulo_match = re.search(r"^##\s*(.+)$", bloco, re.MULTILINE)
        url_match = re.search(r"-\s*URL:\s*(\S+)", bloco)
        preco_match = re.search(r"-\s*Preço:\s*(.+)", bloco)
        local_match = re.search(r"-\s*Local:\s*(.+)", bloco)
        tipo_match = re.search(r"-\s*Tipo:\s*(.+)", bloco)
        caract_match = re.search(r"-\s*Características:\s*(.+)", bloco)

        if not url_match:
            continue  # bloco inesperado, ignora em vez de quebrar tudo

        url = url_match.group(1)
        anuncios.append({
            "listing_id": _extrair_listing_id(url),
            "titulo": titulo_match.group(1).strip() if titulo_match else "",
            "url": url,
            "preco": _parse_preco(preco_match.group(1)) if preco_match else None,
            "local": local_match.group(1).strip() if local_match else "",
            "tipo": tipo_match.group(1).strip() if tipo_match else "",
            **_parse_caracteristicas(caract_match.group(1) if caract_match else ""),
        })
    return anuncios


def buscar_anuncios(query: str) -> list[dict]:
    url = f"{ENDPOINT}?q={quote(query)}"
    resp = requests.get(url, timeout=20, headers={
        "User-Agent": "Mozilla/5.0 (compatible; AgenteImoveisBot/0.1)"
    })
    resp.raise_for_status()
    return _parse_resposta(resp.text)
