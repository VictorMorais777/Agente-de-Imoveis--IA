import json
import logging
import os
import re
import unicodedata
import uuid

import requests

logger = logging.getLogger(__name__)

URL_BUSCA = "https://apigw.prod.quintoandar.com.br/house-listing-search/v3/search/list"
URL_NOMINATIM = "https://nominatim.openstreetmap.org/search"

CACHE_PATH = "geocoding_cache.json"

HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://www.quintoandar.com.br",
    "Referer": "https://www.quintoandar.com.br/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
}

TIPOS_IMOVEL = {
    "apartamento": "APARTMENT",
    "casa": "HOME",
    "kitnet": "APARTMENT",
    "studio": "APARTMENT",
}

CAMPOS = [
    "id", "coverImage", "rent", "totalCost", "salePrice",
    "iptuPlusCondominium", "area", "address", "regionName", "city",
    "type", "forRent", "forSale", "bedrooms", "parkingSpaces", "suites",
    "neighbourhood", "bathrooms", "isFurnished", "amenities",
    "shortRentDescription",
]


def _remover_acentos(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _montar_slug(cidade: str, estado_sigla: str) -> str:
    cidade_limpa = _remover_acentos(cidade).lower().strip()
    cidade_slug = re.sub(r"[^a-z0-9]+", "-", cidade_limpa).strip("-")
    return f"{cidade_slug}-{estado_sigla.lower()}-brasil"


def _carregar_cache() -> dict:
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def _salvar_cache(cache: dict):
    try:
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except OSError:
        logger.exception("Falha ao salvar cache de geocodificação")


def _geocodificar(cidade: str, estado: str) -> dict | None:
    chave = f"{cidade}|{estado}".lower()
    cache = _carregar_cache()
    if chave in cache:
        return cache[chave]

    resp = requests.get(URL_NOMINATIM, params={
        "city": cidade, "state": estado, "country": "Brazil",
        "format": "json", "limit": 1,
    }, headers={"User-Agent": "AgenteImoveisBot/0.1 (uso pessoal)"}, timeout=20)
    resultados = resp.json()
    if not resultados:
        return None

    geo = resultados[0]
    sul, norte, oeste, leste = map(float, geo["boundingbox"])
    resultado = {
        "lat": float(geo["lat"]),
        "lng": float(geo["lon"]),
        "viewport": {"north": norte, "south": sul, "east": leste, "west": oeste},
    }
    cache[chave] = resultado
    _salvar_cache(cache)
    return resultado


def _extrair_quartos_minimo(requisitos: list[str]) -> int | None:
    for req in requisitos:
        match = re.search(r"(\d+)\s*quart", req.lower())
        if match:
            return int(match.group(1))
    return None


def _parse_hit(hit: dict) -> dict:
    s = hit["_source"]
    listing_id = str(s["id"])
    return {
        "fonte": "quintoandar",
        "listing_id": f"qa-{listing_id}",
        "titulo": f"{s.get('type', 'Imóvel')} em {s.get('neighbourhood') or s.get('regionName') or ''}".strip(),
        "url": f"https://www.quintoandar.com.br/imovel/{listing_id}",
        "preco": s.get("rent") if s.get("forRent") else s.get("salePrice"),
        "local": f"{s.get('neighbourhood') or s.get('regionName') or ''}, {s.get('city', '')}".strip(", "),
        "tipo": s.get("type", ""),
        "quartos": s.get("bedrooms"),
        "banheiros": s.get("bathrooms"),
        "vagas": s.get("parkingSpaces"),
        "area_m2": s.get("area"),
    }


def buscar_anuncios(perfil: dict, cidade: str, segunda_pagina: bool = False) -> list[dict]:
    estado = perfil.get("estado")
    if not estado:
        return []

    geo = _geocodificar(cidade, estado)
    if geo is None:
        logger.warning("Não consegui geocodificar %s/%s — pulando QuintoAndar pra essa cidade", cidade, estado)
        return []

    slug = _montar_slug(cidade, estado)
    tipo_imovel = (perfil.get("tipo_imovel") or "").lower()
    house_type = TIPOS_IMOVEL.get(tipo_imovel)
    quartos_min = _extrair_quartos_minimo(perfil.get("requisitos") or [])
    device_id = str(uuid.uuid4())

    body = {
        "slug": slug,
        "topics": [],
        "context": {
            "deviceId": device_id, "isSSR": False, "listShowing": False,
            "mapShowing": True, "numPhotos": 12, "userId": device_id,
        },
        "fields": CAMPOS,
        "filters": {
            "unknownSlugs": [],
            "enableFlexibleSearch": True,
            "businessContext": "RENT" if perfil.get("modalidade") == "aluguel" else "SALE",
            "availability": "ANY",
            "blocklist": [],
            "categories": [],
            "excludedSpecialConditions": [],
            "houseSpecs": {
                "area": {"range": {}},
                "houseTypes": [house_type] if house_type else [],
                "amenities": [],
                "installations": [],
                "bathrooms": {"range": {}},
                "bedrooms": {"range": {"min": quartos_min} if quartos_min else {}},
                "parkingSpace": {"range": {}},
                "suites": {"range": {}},
            },
            "location": {
                "coordinate": {"lat": geo["lat"], "lng": geo["lng"]},
                "countryCode": "BR",
                "neighborhoods": [],
                "viewport": geo["viewport"],
            },
            "occupancy": "ANY",
            "origin": "HYBRID",
            "partnerIds": [],
            "priceRange": [],
            "selectedHouses": [],
            "specialConditions": [],
        },
        "locationDescriptions": [{"description": slug}],
        "pagination": {"pageSize": 15, "offset": 15 if segunda_pagina else 0},
        "sorting": {"criteria": "RELEVANCE", "order": "DESC"},
    }

    resp = requests.post(URL_BUSCA, json=body, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    hits = data.get("hits", {}).get("hits", [])
    return [_parse_hit(h) for h in hits]

