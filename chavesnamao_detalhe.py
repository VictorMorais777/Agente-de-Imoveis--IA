import json
import re

import requests

PALAVRAS_DE_ALERTA = [
    "sem escritura",
    "documentação pendente",
    "imóvel ocupado",
    "ocupado por terceiros",
    "não aceita financiamento",
    "somente à vista",
    "não negocia",
    "taxa de administração",
    "condomínio alto",
]


def _extrair_descricao(html: str) -> str | None:
    marcador_inicio = '\\"descriptionRaw\\":\\"'
    marcador_fim = '\\",\\"'

    inicio = html.find(marcador_inicio)
    if inicio == -1:
        return None
    inicio += len(marcador_inicio)

    fim = html.find(marcador_fim, inicio)
    if fim == -1:
        return None

    bruto = html[inicio:fim]
    try:
        uma_vez = json.loads(f'"{bruto}"')
        duas_vezes = json.loads(f'"{uma_vez}"')
        return duas_vezes
    except json.JSONDecodeError:
        return None


def _extrair_nivel_anunciante(html: str) -> str | None:
    match = re.search(r"Anunciante ([A-Za-zÀ-ÿ]+)</span>", html)
    return match.group(1) if match else None


def _extrair_creci(html: str) -> str | None:
    match = re.search(r"CRECI\s*([\d.\-/]+)", html)
    return match.group(1) if match else None


def _extrair_ultima_atualizacao(html: str) -> str | None:
    match = re.search(
        r"Última atualização:.*?<time[^>]*>([^<]+)</time>", html, re.DOTALL
    )
    return match.group(1).strip() if match else None


def _detectar_alertas(descricao: str | None) -> list[str]:
    if not descricao:
        return []
    descricao_lower = descricao.lower()
    return [palavra for palavra in PALAVRAS_DE_ALERTA if palavra in descricao_lower]


def buscar_detalhes(url: str) -> dict:
    resp = requests.get(url, timeout=20, headers={
        "User-Agent": "Mozilla/5.0 (compatible; AgenteImoveisBot/0.1)"
    })
    resp.raise_for_status()
    html = resp.text

    descricao = _extrair_descricao(html)
    return {
        "nivel_anunciante": _extrair_nivel_anunciante(html),
        "creci": _extrair_creci(html),
        "ultima_atualizacao": _extrair_ultima_atualizacao(html),
        "descricao": descricao,
        "alertas": _detectar_alertas(descricao),
    }
