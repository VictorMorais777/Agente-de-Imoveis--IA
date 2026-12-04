# Agente de Imóveis (Custo Zero)

Bot de Telegram que conduz um onboarding em linguagem natural, extrai o
perfil de busca com o Gemini (Google AI Studio, camada gratuita) e salva
tudo em SQLite. Esta é a fase 1 (onboarding) — a busca/análise de anúncios
(módulo 2) entra depois, reaproveitando `database.py`.

## 1. Criar o bot no Telegram
1. Abra uma conversa com **@BotFather** no Telegram.
2. Mande `/newbot`, escolha um nome e um username (precisa terminar em `bot`).
3. Copie o token que ele te der.

## 2. Pegar a chave gratuita do Gemini
1. Acesse https://aistudio.google.com/apikey
2. Crie uma API key gratuita.

## 3. Configurar o projeto
```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edite o .env e cole seu TELEGRAM_BOT_TOKEN e GEMINI_API_KEY
```

## 4. Rodar localmente
```bash
python bot.py
```
Abra o Telegram, procure seu bot pelo username e mande `/start`.

## Comandos disponíveis
- `/start` — inicia (ou retoma) o cadastro do perfil de busca.
- `/perfil` — mostra o perfil atual salvo.
- `/recomecar` — apaga o perfil de busca atual e reinicia o onboarding do zero (pede confirmação antes).
- Qualquer outra mensagem de texto é interpretada pela IA: durante o
  onboarding, completa o cadastro; depois de completo, atualiza os filtros.

## Estrutura
```
config.py          # variáveis de ambiente (tokens/chaves)
database.py         # SQLite: perfil de busca + anúncios já vistos
gemini_client.py     # chamada à API do Gemini com Structured Outputs (JSON)
bot.py               # bot do Telegram (onboarding + comandos)
```

## Próximos passos (módulo 2, ainda não incluído)
- Coleta de anúncios novos (e-mail IMAP de portais ou feeds sem bloqueio).
- Cálculo de preço/m² e comparação com a média do bairro.
- Detecção de "pegadinhas" na descrição (sem escritura, condomínio alto, imóvel ocupado).
- Job agendado (ex: `tasks.py` + cron, ou `JobQueue` do próprio
  `python-telegram-bot`) que roda a busca periodicamente e usa
  `database.listing_ja_visto` / `marcar_listing_visto` para não repetir envio.
- Deploy em hospedagem gratuita 24h (Oracle Cloud Free Tier, Render ou Koyeb).

## Hospedagem gratuita 24h — observação
`app.run_polling()` precisa de um processo rodando continuamente. Render e
Koyeb no plano free "dormem" serviços web sem tráfego HTTP — para um bot que
fica esperando mensagens, a opção mais estável sem custo é uma VM do
**Oracle Cloud Free Tier** (sempre grátis, sem sleep).
