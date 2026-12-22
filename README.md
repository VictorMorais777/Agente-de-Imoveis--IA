# 🏡 Agente Inteligente de Busca de Imóveis

Um agente inteligente desenvolvido em Python que automatiza a busca de imóveis de acordo com as preferências do usuário, utilizando Inteligência Artificial para interpretar solicitações em linguagem natural e encontrar anúncios compatíveis em diferentes plataformas imobiliárias.

O projeto integra a API do Google Gemini, banco de dados SQLite e um bot do Telegram para proporcionar uma experiência de busca personalizada e automatizada.

---

## 🚀 Funcionalidades

- **Interpretação com IA:** utiliza Google Gemini para compreender mensagens em português e extrair preferências imobiliárias.
- **Busca automatizada:** consulta anúncios em diferentes plataformas imobiliárias, incluindo QuintoAndar e Chaves na Mão.
- **Filtros personalizados:** considera modalidade (compra ou aluguel), tipo de imóvel, localização, orçamento, quantidade de quartos e outros requisitos.
- **Notificações pelo Telegram:** envia anúncios encontrados diretamente ao usuário.
- **Gerenciamento de perfis:** armazena preferências de busca para permitir consultas recorrentes.
- **Monitoramento de anúncios:** verifica periodicamente novas oportunidades de acordo com os critérios cadastrados.
- **Paginação de resultados:** permite ampliar as buscas para encontrar mais anúncios.

## 🧠 Como funciona

O agente utiliza Inteligência Artificial para transformar mensagens comuns em filtros estruturados de pesquisa.

**Exemplo de solicitação:**

> Estou procurando um apartamento para alugar em Mogi das Cruzes, com dois quartos, vaga de garagem e orçamento de até R$ 2.500.

A partir dessa mensagem, o Gemini identifica as preferências e organiza os dados para que o sistema realize as buscas automaticamente.

### Fluxo de funcionamento

1. O usuário envia uma mensagem pelo Telegram.
2. O Gemini interpreta a solicitação e extrai os critérios de busca.
3. As preferências são armazenadas no SQLite.
4. O sistema consulta as plataformas imobiliárias.
5. Os resultados são processados e filtrados.
6. Os anúncios encontrados são enviados ao usuário pelo Telegram.

## 🛠️ Tecnologias utilizadas

| Tecnologia | Aplicação |
|---|---|
| Python | Linguagem principal |
| Google Gemini API | Interpretação de linguagem natural |
| SQLite | Armazenamento de perfis e dados |
| Telegram Bot API | Interface e notificações |
| Requests | Requisições HTTP |
| Python Telegram Bot | Gerenciamento do bot |

## 🎯 Objetivo do projeto

Este projeto foi desenvolvido com o objetivo de explorar aplicações práticas de Inteligência Artificial, automação e integração entre serviços.

A proposta é simplificar a procura por imóveis, reduzindo a necessidade de pesquisar manualmente em diferentes plataformas e permitindo que o usuário receba oportunidades alinhadas às suas preferências.

---

**Desenvolvido com Python, Inteligência Artificial e automação.** 🏡