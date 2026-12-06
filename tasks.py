import logging

from telegram.ext import ContextTypes

from chavesnamao_client import buscar_anuncios, montar_query
from database import listar_perfis_completos, listing_ja_visto, marcar_listing_visto

logger = logging.getLogger(__name__)


def _calcular_media_preco_m2(anuncios: list[dict]) -> float | None:
    valores = [
        a["preco"] / a["area_m2"]
        for a in anuncios
        if a.get("preco") and a.get("area_m2")
    ]
    return sum(valores) / len(valores) if valores else None


def _formatar_mensagem(anuncio: dict, media_preco_m2: float | None = None) -> str:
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

    linhas.append(anuncio["url"])
    return "\n".join(linhas)


async def verificar_novos_anuncios(context: ContextTypes.DEFAULT_TYPE):
    perfis = listar_perfis_completos()
    logger.info("Verificando anúncios novos para %d perfil(is)...", len(perfis))

    for perfil in perfis:
        telegram_id = perfil["telegram_id"]
        query = montar_query(perfil)

        try:
            anuncios = buscar_anuncios(query)
        except Exception:
            logger.exception("Falha ao buscar anúncios para %s (query: %s)", telegram_id, query)
            continue

        orcamento_max = perfil.get("orcamento_max")
        media_preco_m2 = _calcular_media_preco_m2(anuncios)

        for anuncio in anuncios:
            if orcamento_max and anuncio.get("preco") and anuncio["preco"] > orcamento_max:
                continue

            if listing_ja_visto(telegram_id, anuncio["listing_id"]):
                continue

            marcar_listing_visto(telegram_id, anuncio["listing_id"])

            try:
                await context.bot.send_message(
                    chat_id=telegram_id,
                    text=_formatar_mensagem(anuncio, media_preco_m2),
                    parse_mode="Markdown",
                )
            except Exception:
                logger.exception("Falha ao enviar anúncio para %s", telegram_id)
