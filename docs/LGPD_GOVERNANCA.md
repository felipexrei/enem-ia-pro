# Governança LGPD, Infraestrutura e Resposta a Incidentes — ENEM IA PRO 2.0

Este documento reúne os controles internos (itens 7–14 e 26–29 do checklist) necessários para publicar o **ENEM IA PRO** em produção com segurança jurídica e técnica.

## 1. Inventário de Dados (RoPA — Art. 37 da LGPD)
| Dado | Onde é armazenado | Finalidade | Base Legal (LGPD) | Retenção | Compartilhamento |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Nome e E-mail do estudante | `.enem_data.json` (servidor) / `localStorage` | Identificação do perfil e histórico separado | Execução de contrato / Legítimo interesse (Art. 7º, V) | Até exclusão pelo titular | Não compartilhado com terceiros |
| Histórico de questões e redações | `.enem_data.json` por `user_id` | Painel de evolução e revisão pedagógica | Execução do serviço educacional (Art. 7º, V) | Até exclusão pelo titular | Enviado apenas se o usuário ativar API externa (Gemini) |
| Chaves de API (`Gemini`, `ElevenLabs`, `OpenAI`) | `.enem_secrets.json` (somente servidor) | Autenticação de IA e Voz sob demanda | Execução do serviço (Art. 7º, V) | Até remoção nas configurações | Apenas ao respectivo provedor quando acionado |
| Registro de consentimento de cookies | `.enem_consents.json` / `localStorage` | Prova auditável de aceite/recusa (data, hora, IP, versão) | Cumprimento de obrigação legal (Art. 7º, II) | 5 anos (auditoria) | Interno |

## 2. Minimização de Dados (Art. 6º, III)
- O aplicativo coleta apenas **nome** e **e-mail** (ou funciona em **Modo Visitante** sem persistência em disco).
- Não são coletados CPF, telefone, endereço ou dados sensíveis.

## 3. Permissões do Aplicativo (iOS / Android) e SDKs
- **Câmera e Galeria**: usadas exclusivamente quando o estudante envia foto de questão ou redação. Permissão do sistema operacional não substitui a base legal da LGPD.
- **Áudio**: reprodução das explicações do Professor IA.
- **SDKs de Terceiros**: o pacote base não inclui SDKs de anúncios (`ads`), rastreamento comportamental ou analytics invasivos. Chamadas externas ocorrem apenas para geração de voz ou IA quando configuradas.

## 4. Plano de Resposta a Incidentes (Resolução CD/ANPD nº 15/2024)
1. **Detecção e Contenção**: identificar o incidente, revogar chaves expostas (`.enem_secrets.json`) e isolar o servidor afetado.
2. **Avaliação de Risco**: verificar se houve acesso não autorizado a dados pessoais de estudantes ou menores de 18 anos.
3. **Comunicação Oficial**: notificar a **ANPD** e os titulares afetados em até **3 dias úteis** a partir do conhecimento do incidente, conforme **Resolução CD/ANPD nº 15/2024**.
4. **Correção e Registro**: documentar causa raiz, medidas corretivas e atualizar controles.

## 5. Checklist de Produção (Hospedagem / Infraestrutura)
- **HTTPS/SSL obrigatório**: publicar o site e a API atrás de proxy reverso com TLS/SSL válido (ex.: Cloudflare, Nginx + Let's Encrypt, Vercel ou Render). Nunca expor em `http://` público.
- **CDN & Cache**: ativar CDN geodistribuída, compressão Gzip/Brotli, cache de assets estáticos e minificação no deploy.
- **Backups automáticos**: configurar rotina diária de backup criptografado de `.enem_data.json` e `.enem_consents.json` com teste mensal de restauração.
- **Contratos DPA**: firmar Aditivos de Processamento de Dados (DPA) com provedores de hospedagem e APIs utilizadas em produção.
- **Monitoramento**: acompanhar uptime e Core Web Vitals (`LCP`, `INP`, `CLS`).
