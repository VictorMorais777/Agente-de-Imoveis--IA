import re
from urllib.parse import quote

import requests

ENDPOINT = "https://www.chavesnamao.com.br/.well-known/search"


def montar_query(perfil: dict, cidade: str) -> str:
    modalidade = "para alugar" if perfil.get("modalidade") == "aluguel" else "à venda"
    tipo = perfil.get("tipo_imovel") or "imóvel"
    local = cidade

    partes = [f"{tipo} {modalidade}"]
    if local:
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
    match = re.search(r"R\$\s*([\d.,]+)", texto)
    if not match:
        return None
    valor = match.group(1).replace(".", "").replace(",", ".")
    try:
        return float(valor)
    except ValueError:
        return None


def _parse_caracteristicas(texto: str) -> dict:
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
    match = re.search(r"id-(\d+)", url)
    return match.group(1) if match else url


def _parse_resposta(markdown: str) -> list[dict]:
    blocos = markdown.split("\n---\n")
    anuncios = []
    for bloco in blocos[1:]:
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
            continue

        url = url_match.group(1)
        anuncios.append({
            "fonte": "chavesnamao",
            "listing_id": _extrair_listing_id(url),
            "titulo": titulo_match.group(1).strip() if titulo_match else "",
            "url": url,
            "preco": _parse_preco(preco_match.group(1)) if preco_match else None,
            "local": local_match.group(1).strip() if local_match else "",
            "tipo": tipo_match.group(1).strip() if tipo_match else "",
            **_parse_caracteristicas(caract_match.group(1) if caract_match else ""),
        })
    return anuncios


def buscar_anuncios(query: str, segunda_pagina: bool = False) -> list[dict]:
    url = f"{ENDPOINT}?q={quote(query)}"
    if segunda_pagina:
        url += "&offset=15"
    resp = requests.get(url, timeout=20, headers={
        "User-Agent": "Mozilla/5.0 (compatible; AgenteImoveisBot/0.1)"
    })
    resp.raise_for_status()
    return _parse_resposta(resp.text)
