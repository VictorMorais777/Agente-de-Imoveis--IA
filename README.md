# 🏡 Agente de Imóveis (Custo Zero)

Bot de Telegram que conduz um onboarding em linguagem natural, extrai o perfil
de busca com o Gemini (Google AI Studio, camada gratuita), busca anúncios
reais em duas fontes e envia só os que fazem sentido pro usuário — tudo
rodando em cima de ferramentas gratuitas, sem assinatura de nenhum serviço.

---

## 🚀 Funcionalidades

- **Onboarding conversacional:** entende pedidos em português como "quero
  alugar um apartamento em Mogi das Cruzes, 2 quartos, até R$ 2.500" e extrai
  modalidade, tipo de imóvel, cidade(s), estado, orçamento, requisitos e
  restrições — perguntando só o que faltar.
- **Múltiplas cidades por perfil:** "Ilhabela ou Ubatuba" vira uma busca em
  cada cidade, com os resultados combinados.
- **Duas fontes de anúncios:** Chaves na Mão e QuintoAndar, consultadas em
  paralelo para cada cidade (ver seção *Fontes de dados* abaixo).
- **Resultado imediato:** assim que o onboarding termina, já busca e manda os
  anúncios na hora — não precisa esperar o ciclo periódico.
- **Botão "mostrar mais imóveis":** pede uma segunda leva de resultados sob
  demanda, com aviso honesto quando não há mais nada pra mostrar.
- **Monitoramento periódico:** a cada 30 minutos, verifica anúncios novos pra
  todos os perfis cadastrados e avisa só quem bate com o perfil.
- **Análise automática de cada anúncio:**
  - Preço por m² comparado à média dos anúncios do mesmo lote de busca.
  - Selo de confiabilidade (nível do anunciante, CRECI, última atualização) —
    só para anúncios do Chaves na Mão.
  - Alerta de palavras-chave de risco na descrição (ex: "sem escritura",
    "imóvel ocupado") — idem.
- **Atualização de filtros pelo próprio chat:** "meu orçamento subiu pra 400
  mil" atualiza o perfil sem precisar recomeçar.
- **`/recomecar`:** zera o perfil e reinicia o cadastro do zero, com
  confirmação antes de apagar.
- **Multiusuário:** cada pessoa que conversa com o bot ganha um perfil
  isolado automaticamente (chave: `telegram_id`).
- **Resiliente a falhas:** retry com backoff em erros transitórios do Gemini,
  isolamento de erro por fonte/cidade/perfil (uma falha não derruba o resto),
  delay educado entre requisições, timeout no SQLite para acesso concorrente.

## 🧠 Como funciona

1. O usuário manda `/start` e descreve o que procura em linguagem natural.
2. O Gemini extrai os campos em JSON estruturado (Structured Outputs).
3. O perfil é salvo no SQLite; o que faltar é perguntado objetivamente.
4. Perfil completo → busca imediata nas duas fontes, pra cada cidade.
5. Cada anúncio passa pelo filtro de orçamento (feito no nosso código, não
   confiando nas fontes) e pela checagem de duplicata.
6. Anúncios novos são enviados no Telegram, com preço/m² e selo de
   confiabilidade quando disponível.
7. A cada 30 minutos, o job repete o processo pra todos os perfis
   cadastrados — e só avisa quando há algo novo.

## 🌐 Fontes de dados

| Fonte | Como funciona | Observações |
|---|---|---|
| **Chaves na Mão** | Endpoint oficial, documentado pelo próprio site para agentes de IA (`llms.txt` / `meta-agent`) | Mais estável — é a única fonte com selo de confiabilidade e análise de descrição |
| **QuintoAndar** | API interna do site, obtida por engenharia reversa (DevTools) | Mais frágil — não é documentada publicamente, pode quebrar se o site mudar; cobertura geográfica limitada às cidades onde o QuintoAndar atua diretamente |

**ZAP Imóveis foi avaliado e descartado:** a API interna dele devolveu erro
500 mesmo nos casos mais simples (ex: busca em São Paulo), indicando que
provavelmente exige autenticação/sessão que não temos como replicar de forma
estável.

## 🛠️ Tecnologias utilizadas

| Tecnologia | Aplicação |
|---|---|
| Python | Linguagem principal |
| Google Gemini API (camada gratuita) | Interpretação de linguagem natural |
| SQLite | Perfis de busca e controle de anúncios já vistos |
| python-telegram-bot | Interface, comandos e job periódico |
| Requests | Requisições HTTP às APIs |
| Nominatim (OpenStreetMap) | Geocodificação de cidades para a busca do QuintoAndar |

## 📂 Estrutura do projeto

```
config.py              # variáveis de ambiente (tokens/chaves)
database.py            # SQLite: perfis de busca + anúncios já vistos
gemini_client.py       # extração de perfil via Gemini (com retry)
chavesnamao_client.py  # busca de anúncios no Chaves na Mão
chavesnamao_detalhe.py # descrição completa, CRECI, selo de confiabilidade
quintoandar_client.py  # busca de anúncios no QuintoAndar (+ geocodificação)
tasks.py               # orquestra a busca nas duas fontes, análise e envio
bot.py                 # bot do Telegram (onboarding, comandos, botões)
```

## ⚙️ Configuração

### 1. Criar o bot no Telegram
Fale com o **@BotFather**, mande `/newbot`, escolha nome e username (termina
em `bot`) e guarde o token gerado.

### 2. Pegar a chave gratuita do Gemini
Crie uma API key gratuita em https://aistudio.google.com/apikey

### 3. Instalar e configurar
```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edite o .env e cole seu TELEGRAM_BOT_TOKEN e GEMINI_API_KEY
```

### 4. Rodar
```bash
python bot.py
```
Procure seu bot no Telegram pelo username e mande `/start`.

## 💬 Comandos disponíveis

- `/start` — inicia (ou retoma) o cadastro do perfil de busca.
- `/perfil` — mostra o perfil atual salvo.
- `/recomecar` — apaga o perfil e reinicia o onboarding (pede confirmação).
- Qualquer outra mensagem é interpretada pela IA: completa o onboarding,
  atualiza filtros, ou é tratada como conversa neutra se não tiver dado
  extraível.

## ⚠️ Limitações conhecidas

- **Paginação:** o Chaves na Mão só expõe duas levas fixas de ~15 anúncios
  por busca (não é paginação real além disso) — por isso o botão "mostrar
  mais" só funciona uma vez por busca.
- **Tipos de imóvel do QuintoAndar:** só `apartamento`, `casa`, `kitnet` e
  `studio` são mapeados; qualquer outro tipo busca sem filtro de categoria.
- **Selo de confiabilidade:** só existe para anúncios do Chaves na Mão.
- **"Média do bairro":** hoje é calculada só sobre o lote retornado na busca
  atual, não sobre um histórico de mercado real — fica mais precisa com o
  tempo, conforme o bot acumula dados (ainda não implementado).
- **Hospedagem:** o bot ainda roda localmente (no PC de quem o mantém) — o
  deploy em nuvem (Oracle Cloud Free Tier, bloqueado para pessoa física no
  Brasil no momento) ficou pausado até a limitação ser resolvida ou outra
  alternativa ser escolhida.

---

**Desenvolvido com Python, Inteligência Artificial e automação.** 🏡
