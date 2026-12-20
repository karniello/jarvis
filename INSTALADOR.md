# Instalador do Jarvis - Guia Rapido

> Autor: Ápio Carniello e Silva — Marion (fork do Jarvis de Mateus Miranda, licença MIT).

## O que foi instalado

O Jarvis agora inclui:

| Recurso | O que faz | Como usar |
|---------|-----------|-----------|
| **Modo automatico** | Detecta internet e escolhe online ou local | `jarvis --modo auto` (padrão) |
| **Modo local (100% offline)** | Funciona sem internet usando Ollama + Whisper + Piper | `jarvis --modo local` |
| **Modo online** | Usa o Google Gemini (requer chave) | `jarvis --modo orb` |
| **Novas ferramentas** | Calendario, brilho, captura de tela, info sistema | Automatico |
| **WhatsApp / Telegram** | Preparar/envio de mensagens | Permissao "Enviar mensagens" |
| **Modo automatico de inicializacao** | Abre sozinho ao ligar o PC | Atalho na pasta Inicializacao |

## Requisitos minimos

- Windows 10 ou 11
- Python 3.12 (ja instalado no seu PC)
- Microfone (qualquer um, inclusive notebook)
- Fone de ouvido (recomendado)
- Chave gratuita do Google: https://aistudio.google.com/apikey

## Para usar o modo LOCAL (sem internet)

O modo local nao precisa de chave nem de internet, mas precisa do **Ollama**:

1. Baixe e instale o Ollama: https://ollama.com
2. Abra o terminal e rode:
   ```
   ollama pull qwen2.5:3b
   ollama serve
   ```
3. Deixe o terminal do Ollama aberto.
4. No terminal do Jarvis, rode:
   ```
   jarvis --modo local
   ```

## Para usar o modo ONLINE (com internet)

1. Obtenha uma chave gratuita em: https://aistudio.google.com/apikey
2. Abra o Jarvis e cole a chave quando solicitado
3. Configure microfone, voz e permissoes na engrenagem

## Integracao com WhatsApp e Telegram

### WhatsApp
- Diga: "manda um whatsapp para 5511999999999 dizendo oi"
- O WhatsApp Web abre com a mensagem pronta
- Voce clica em Enviar (o Jarvis nunca envia sozinho)

### Telegram
- Crie um bot com o @BotFather no Telegram
- Defina as variaveis:
  - `JARVIS_TELEGRAM_TOKEN` = token do bot
  - `JARVIS_TELEGRAM_CHAT_ID` = seu chat_id

## Pastas importantes

| Item | Caminho |
|------|---------|
| Chaves e configuracoes | `%APPDATA%\Jarvis\.env` |
| Preferencias | `%APPDATA%\Jarvis\preferencias.json` |
| Logs | `%APPDATA%\Jarvis\logs\jarvis.log` |
| Memoria de conversa | `%APPDATA%\Jarvis\memoria.json` |

## Desinstalacao

Configuracoes do Windows > Aplicativos > Jarvis > Desinstalar.
Ou simplesmente delete a pasta do projeto e o atalho da Area de Trabalho.

## Seguranca

- Todas as acoes estao em uma lista fechada (a IA nao executa comandos livres)
- Permissoes comecam DESLIGADAS (voce liga o que quiser)
- E-mail nunca e enviado sozinho (vode revisa e clica em Enviar)
- Apagar so com clique manual em "Sim" na janela do Windows
- Pastas do sistema (Windows, Program Files, chaves, etc.) sao protegidas

## Suporte

- Repositorio: https://github.com/karniello/jarvis
- Problemas comuns: veja o arquivo README.md na secao "Problemas comuns"