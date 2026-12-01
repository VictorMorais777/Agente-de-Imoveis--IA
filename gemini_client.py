import json
import requests

from config import GEMINI_API_KEY, GEMINI_MODEL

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
    resp = requests.post(URL, json=body, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    texto_json = data["candidates"][0]["content"]["parts"][0]["text"]
    extraido = json.loads(texto_json)

    for campo in ["modalidade", "tipo_imovel", "cidades", "bairros",
                  "orcamento_max", "requisitos", "restricoes"]:
        extraido.setdefault(campo, None)
    return extraido
