import json
import time

import requests

from config import GEMINI_API_KEY, GEMINI_MODEL

CODIGOS_TRANSITORIOS = {429, 500, 502, 503, 504}
TENTATIVAS_MAXIMAS = 3
ESPERA_BASE_SEGUNDOS = 2

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
)

SCHEMA = {
    "type": "object",
    "properties": {
        "modalidade": {"type": "string", "enum": ["compra", "aluguel"], "nullable": True},
        "tipo_imovel": {"type": "string", "nullable": True},
        "cidades": {"type": "array", "items": {"type": "string"}, "nullable": True},
        "estado": {"type": "string", "nullable": True},
        "bairros": {"type": "array", "items": {"type": "string"}, "nullable": True},
        "orcamento_max": {"type": "number", "nullable": True},
        "requisitos": {"type": "array", "items": {"type": "string"}, "nullable": True},
        "restricoes": {"type": "array", "items": {"type": "string"}, "nullable": True},
    },
}

PROMPT_SISTEMA = """\
Você extrai preferências de busca de imóveis de mensagens em português do Brasil.
Devolva APENAS os campos que a mensagem realmente mencionar; deixe os demais nulos.
Não invente valores. "modalidade" só pode ser "compra" ou "aluguel".
"orcamento_max" é um número em reais (sem "R$", sem pontos de milhar).
"requisitos" são coisas que o usuário QUER (ex: "2 quartos", "vaga de garagem").
"restricoes" são coisas que o usuário NÃO aceita (ex: "sem fiador", "térreo não").
"estado" é a sigla de 2 letras do estado brasileiro (ex: "SP", "BA", "RJ").
Só preencha "estado" se o usuário mencionar o estado explicitamente ou citar
uma referência inequívoca a ele (ex: "litoral norte de São Paulo" -> "SP").
Nunca adivinhe o estado só pelo nome da cidade quando não houver pista nenhuma
no texto — nesse caso deixe nulo, mesmo que você "ache" que sabe.
"""


def extract_profile(texto_usuario: str) -> dict:
    body = {
        "system_instruction": {"parts": [{"text": PROMPT_SISTEMA}]},
        "contents": [{"role": "user", "parts": [{"text": texto_usuario}]}],
        "generationConfig": {
            "response_mime_type": "application/json",
            "response_schema": SCHEMA,
            "temperature": 0,
        },
    }
    ultimo_erro = None
    for tentativa in range(1, TENTATIVAS_MAXIMAS + 1):
        resp = requests.post(URL, json=body, timeout=30)
        if resp.status_code not in CODIGOS_TRANSITORIOS:
            break
        ultimo_erro = resp
        if tentativa < TENTATIVAS_MAXIMAS:
            time.sleep(ESPERA_BASE_SEGUNDOS * tentativa)
    resp.raise_for_status()
    data = resp.json()
    texto_json = data["candidates"][0]["content"]["parts"][0]["text"]
    extraido = json.loads(texto_json)
    for campo in ["modalidade", "tipo_imovel", "cidades", "estado", "bairros",
                  "orcamento_max", "requisitos", "restricoes"]:
        extraido.setdefault(campo, None)
    return extraido
