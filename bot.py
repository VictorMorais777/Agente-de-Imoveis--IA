"""
Bot de Telegram do Agente de Imóveis.

Fluxo:
- /start -> garante que existe um perfil no banco e manda a pergunta aberta inicial.
- Qualquer mensagem de texto -> manda para o Gemini extrair campos, mescla no
  perfil, checa o que ainda falta e pergunta só o que falta (uma pergunta
  objetiva por vez, sem gastar IA pra isso).
- Quando todos os campos obrigatórios estiverem preenchidos, confirma o
  perfil e libera o modo "já posso buscar imóveis pra você".
- /perfil -> mostra o perfil atual a qualquer momento.
- Depois de completo, qualquer mensagem nova é tratada como ATUALIZAÇÃO de
  filtro (ex: "mudei de ideia, agora quero até 300 mil"), passando de novo
  pelo extrator.

Este arquivo cuida só da CONVERSA. A busca real de imóveis (módulo 2 —
e-mail/feeds, cálculo de preço/m², alertas) entra depois, chamada por um
job agendado (ex: em outro arquivo tasks.py) que usa as mesmas funções de
database.py.
"""
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import TELEGRAM_BOT_TOKEN
from database import (
    init_db,
    ensure_profile_exists,
    get_profile,
    upsert_profile_fields,
    campos_faltando,
    marcar_onboarding_completo,
    resetar_perfil,
)
from gemini_client import extract_profile
from tasks import verificar_novos_anuncios

# Intervalo entre buscas, em segundos. 1800 = a cada 30 minutos. Cuidado ao
# baixar demais: cada execução faz 1 request por perfil cadastrado.
INTERVALO_BUSCA_SEGUNDOS = 1800

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Pergunta objetiva pra cada campo obrigatório que ainda faltar.
PERGUNTAS_CAMPO = {
    "modalidade": "Você quer *comprar* ou *alugar*?",
    "tipo_imovel": "Que tipo de imóvel? (casa, apartamento, kitnet, ponto comercial...)",
    "cidades": "Em quais cidades (ou bairros) você quer buscar?",
    "estado": "Em qual estado fica isso? (sigla, ex: SP, BA, RJ)",
    "orcamento_max": "Qual o valor máximo que você pode pagar?",
}

MENSAGEM_INICIAL = (
    "Oi! Eu vou te ajudar a encontrar imóveis com bom custo-benefício. 🏠\n\n"
    "Pode me contar com suas palavras: é compra ou aluguel, que tipo de imóvel, "
    "em quais cidades/bairros, qual o orçamento máximo e se tem algum requisito "
    "importante (ex: 2 quartos, vaga de garagem) ou restrição (ex: sem fiador)."
)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    ensure_profile_exists(telegram_id)
    await update.message.reply_text(MENSAGEM_INICIAL, parse_mode="Markdown")


async def cmd_perfil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    perfil = get_profile(telegram_id)
    if not perfil:
        await update.message.reply_text("Você ainda não começou o cadastro. Manda /start.")
        return
    await update.message.reply_text(_formatar_perfil(perfil), parse_mode="Markdown")


def _formatar_perfil(perfil: dict) -> str:
    linhas = [
        f"*Modalidade:* {perfil.get('modalidade') or '—'}",
        f"*Tipo de imóvel:* {perfil.get('tipo_imovel') or '—'}",
        f"*Cidades/bairros:* {', '.join(perfil.get('cidades', []) + perfil.get('bairros', [])) or '—'}",
        f"*Estado:* {perfil.get('estado') or '—'}",
        f"*Orçamento máximo:* {perfil.get('orcamento_max') or '—'}",
        f"*Requisitos:* {', '.join(perfil.get('requisitos', [])) or '—'}",
        f"*Restrições:* {', '.join(perfil.get('restricoes', [])) or '—'}",
    ]
    return "\n".join(linhas)


async def cmd_recomecar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["aguardando_confirmacao_reset"] = True
    await update.message.reply_text(
        "Tem certeza que quer apagar seu perfil de busca atual e recomeçar "
        "do zero? Responda *sim* pra confirmar, ou qualquer outra coisa "
        "pra cancelar.",
        parse_mode="Markdown",
    )


async def receber_texto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telegram_id = update.effective_user.id
    texto = update.message.text

    # Trata a confirmação do /recomecar antes de qualquer outra coisa,
    # pra não mandar "sim"/"não" pro extrator do Gemini à toa.
    if context.user_data.get("aguardando_confirmacao_reset"):
        context.user_data["aguardando_confirmacao_reset"] = False
        if texto.strip().lower() in ("sim", "s", "yes", "confirmar"):
            resetar_perfil(telegram_id)
            await update.message.reply_text(
                "Perfil apagado! Vamos começar de novo:\n\n" + MENSAGEM_INICIAL,
                parse_mode="Markdown",
            )
        else:
            await update.message.reply_text("Ok, cancelado — seu perfil continua como estava.")
        return

    ensure_profile_exists(telegram_id)
    await update.message.chat.send_action("typing")

    try:
        extraido = extract_profile(texto)
    except Exception:
        logger.exception("Falha ao chamar o Gemini")
        await update.message.reply_text(
            "Deu um erro ao processar sua mensagem. Pode tentar de novo?"
        )
        return

    upsert_profile_fields(telegram_id, extraido)
    faltando = campos_faltando(telegram_id)

    if faltando:
        proximo = faltando[0]
        pergunta = PERGUNTAS_CAMPO[proximo]
        await update.message.reply_text(
            f"Entendi! Só mais uma coisa: {pergunta}", parse_mode="Markdown"
        )
        return

    perfil = get_profile(telegram_id)
    if not perfil["onboarding_completo"]:
        marcar_onboarding_completo(telegram_id)
        resumo = _formatar_perfil(perfil)
        await update.message.reply_text(
            "Perfeito, seu perfil está completo! Aqui está o que entendi:\n\n"
            f"{resumo}\n\n"
            "A partir de agora vou te avisar aqui quando aparecer um imóvel "
            "bom pra esse perfil. Se quiser mudar algo, é só me falar "
            "(ex: 'na verdade meu orçamento subiu pra 400 mil').",
            parse_mode="Markdown",
        )
    elif any(valor is not None for valor in extraido.values()):
        # Só é "atualização de filtro" se o Gemini realmente extraiu algo
        # novo da mensagem — senão (ex: "boa noite") fica no ramo de baixo.
        resumo = _formatar_perfil(perfil)
        await update.message.reply_text(
            f"Perfil atualizado:\n\n{resumo}", parse_mode="Markdown"
        )
    else:
        # Mensagem sem nenhum dado de busca (ex: saudação, agradecimento).
        await update.message.reply_text(
            "Oi! Seu perfil de busca já está completo e eu vou te avisar "
            "aqui quando aparecer um imóvel bom. Se quiser mudar algum "
            "filtro específico, é só me falar (ex: 'meu orçamento agora é "
            "3 mil'). Se preferir recomeçar tudo do zero, manda /recomecar."
        )


def main():
    init_db()
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("perfil", cmd_perfil))
    app.add_handler(CommandHandler("recomecar", cmd_recomecar))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receber_texto))

    app.job_queue.run_repeating(
        verificar_novos_anuncios,
        interval=INTERVALO_BUSCA_SEGUNDOS,
        first=15,  # espera 15s após o bot subir antes da primeira busca
    )

    logger.info("Bot iniciado. Esperando mensagens...")
    app.run_polling()


if __name__ == "__main__":
    main()
