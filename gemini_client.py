"""
Integração com a API gratuita do Google AI Studio (Gemini).

Uso chamada REST direta (em vez do SDK oficial) de propósito: são só duas
linhas de HTTP, sem dependência extra, e fica fácil trocar depois por outro
provedor gratuito (ex: Groq + Llama 3) caso a cota do Gemini acabe — basta
reescrever esta função mantendo a mesma assinatura (texto -> dict).

A chamada usa "response_schema" (Structured Outputs): o Gemini é obrigado a
devolver um JSON que já bate com o formato que o resto do código espera,
então não precisamos fazer parsing frágil de texto livre.
"""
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
    """Manda o texto do usuário para o Gemini e devolve um dict já no formato
    esperado por database.upsert_profile_fields (chaves ausentes = None)."""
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

    # Garante que todas as chaves existam (mesmo que None) para o resto do
    # código não precisar checar existência toda hora.
    for campo in ["modalidade", "tipo_imovel", "cidades", "estado", "bairros",
                  "orcamento_max", "requisitos", "restricoes"]:
        extraido.setdefault(campo, None)
    return extraido
