import asyncio
import logging

from telegram.ext import ContextTypes

from chavesnamao_client import buscar_anuncios as buscar_anuncios_chavesnamao, montar_query
from chavesnamao_detalhe import buscar_detalhes
from quintoandar_client import buscar_anuncios as buscar_anuncios_quintoandar
from database import listar_perfis_completos, listing_ja_visto, marcar_listing_visto

logger = logging.getLogger(__name__)

DELAY_ENTRE_BUSCAS_SEGUNDOS = 1.5
DELAY_ENTRE_DETALHES_SEGUNDOS = 1.0


def _calcular_media_preco_m2(anuncios: list[dict]) -> float | None:
    valores = [
        a["preco"] / a["area_m2"]
        for a in anuncios
        if a.get("preco") and a.get("area_m2")
    ]
    return sum(valores) / len(valores) if valores else None


def _formatar_selo_confiabilidade(detalhes: dict) -> str | None:
    partes = []
    if detalhes.get("nivel_anunciante"):
        partes.append(detalhes["nivel_anunciante"])
    if detalhes.get("creci"):
        partes.append(f"CRECI {detalhes['creci']}")
    else:
        partes.append("⚠️ sem CRECI (pode ser particular)")

    linha = "🛡 " + " · ".join(partes)
    if not detalhes.get("creci"):
        return linha

    return linha


def _formatar_mensagem(anuncio: dict, media_preco_m2: float | None = None,
                        detalhes: dict | None = None) -> str:
    linhas = [f"🏠 *{anuncio['titulo']}*"]
    if anuncio.get("preco"):
        linhas.append(f"💰 R$ {anuncio['preco']:,.0f}".replace(",", "."))
    if anuncio.get("local"):
        linhas.append(f"📍 {anuncio['local']}")

    if anuncio.get("preco") and anuncio.get("area_m2"):
        preco_m2 = anuncio["preco"] / anuncio["area_m2"]
        linha_m2 = f"📐 R$ {preco_m2:,.0f}/m²".replace(",", ".")
        if media_preco_m2:
            diferenca_pct = (preco_m2 / media_preco_m2 - 1) * 100
            if diferenca_pct <= -10:
                linha_m2 += f" — {abs(diferenca_pct):.0f}% abaixo da média dos anúncios encontrados 👍"
            elif diferenca_pct >= 10:
                linha_m2 += f" — {diferenca_pct:.0f}% acima da média dos anúncios encontrados"
            else:
                linha_m2 += " — na média dos anúncios encontrados"
        linhas.append(linha_m2)

    caract = []
    if anuncio.get("quartos"):
        caract.append(f"{anuncio['quartos']} quartos")
    if anuncio.get("banheiros"):
        caract.append(f"{anuncio['banheiros']} banheiros")
    if anuncio.get("vagas"):
        caract.append(f"{anuncio['vagas']} vagas")
    if anuncio.get("area_m2"):
        caract.append(f"{anuncio['area_m2']} m²")
    if caract:
        linhas.append(" · ".join(caract))

    if detalhes:
        linhas.append(_formatar_selo_confiabilidade(detalhes))
        for alerta in detalhes.get("alertas", []):
            linhas.append(f"⚠️ Descrição menciona: \"{alerta}\"")
        if detalhes.get("ultima_atualizacao"):
            linhas.append(f"🕓 Atualizado em {detalhes['ultima_atualizacao']}")

    linhas.append(anuncio["url"])
    return "\n".join(linhas)


async def verificar_novos_anuncios(context: ContextTypes.DEFAULT_TYPE):
    perfis = listar_perfis_completos()
    logger.info("Verificando anúncios novos para %d perfil(is)...", len(perfis))

    for perfil in perfis:
        try:
            await _processar_perfil(perfil, context)
        except Exception:
            logger.exception(
                "Falha inesperada processando perfil %s", perfil.get("telegram_id")
            )


async def _processar_perfil(
    perfil: dict, context: ContextTypes.DEFAULT_TYPE, segunda_pagina: bool = False
) -> tuple[int, bool]:
    telegram_id = perfil["telegram_id"]
    cidades = perfil.get("cidades") or []
    anuncios: list[dict] = []
    tem_segunda_leva = False
    for cidade in cidades:
        query = montar_query(perfil, cidade)
        try:
            resultado_chavesnamao = buscar_anuncios_chavesnamao(query, segunda_pagina=segunda_pagina)
            anuncios.extend(resultado_chavesnamao)
            if not segunda_pagina and len(resultado_chavesnamao) == 15:
                tem_segunda_leva = True
        except Exception:
            logger.exception(
                "Falha ao buscar no Chaves na Mão para %s (query: %s)", telegram_id, query
            )
        await asyncio.sleep(DELAY_ENTRE_BUSCAS_SEGUNDOS)

        try:
            resultado_quintoandar = buscar_anuncios_quintoandar(perfil, cidade, segunda_pagina=segunda_pagina)
            anuncios.extend(resultado_quintoandar)
            if not segunda_pagina and len(resultado_quintoandar) == 15:
                tem_segunda_leva = True
        except Exception:
            logger.exception(
                "Falha ao buscar no QuintoAndar para %s (cidade: %s)", telegram_id, cidade
            )
        await asyncio.sleep(DELAY_ENTRE_BUSCAS_SEGUNDOS)

    if not anuncios:
        return 0, False

    orcamento_max = perfil.get("orcamento_max")
    media_preco_m2 = _calcular_media_preco_m2(anuncios)
    enviados = 0

    for anuncio in anuncios:
        if orcamento_max and anuncio.get("preco") and anuncio["preco"] > orcamento_max:
            continue

        if listing_ja_visto(telegram_id, anuncio["listing_id"]):
            continue

        marcar_listing_visto(telegram_id, anuncio["listing_id"])

        detalhes = None
        if anuncio.get("fonte") == "chavesnamao":
            try:
                detalhes = buscar_detalhes(anuncio["url"])
            except Exception:
                logger.exception("Falha ao buscar detalhes de %s", anuncio["url"])
            await asyncio.sleep(DELAY_ENTRE_DETALHES_SEGUNDOS)

        try:
            await context.bot.send_message(
                chat_id=telegram_id,
                text=_formatar_mensagem(anuncio, media_preco_m2, detalhes),
                parse_mode="Markdown",
            )
            enviados += 1
        except Exception:
            logger.exception("Falha ao enviar anúncio para %s", telegram_id)

    return enviados, tem_segunda_leva
