# Changelog

## 0.3.23
- Biblioteca de mídia: seleção múltipla, "selecionar todos", exclusão em lote.
- Cortes: botão "Reproduzir" com player inline do vídeo renderizado.
- Miniaturas com fallback visual quando falham ao carregar.

## 0.3.22
- Mais testes de frontend (api smoke).

## 0.3.21
- Migrações com Alembic (configuração + migração inicial do schema).
- Alembic adicionado às dependências.
- Mais testes de frontend (toast).

## 0.3.20
- Undo/redo no Editor (histórico de trim com atalhos de desfazer/refazer).

## 0.3.19
- Testes de frontend com Vitest + Testing Library (ErrorBoundary).
- Novo script `npm test` / `npm run test:watch`.

## 0.3.18
- React Error Boundary para recuperação de crashes de UI.
- Render em lote de cortes pendentes na página de Cortes.
- Agendamento de publicação com seletor de data/hora no modal.
- Atalhos de teclado no Editor (espaço, setas, home).
- OAuth com atualização automática da lista de contas após autorização.
- Documentação (STATUS.md) atualizada para o estado atual.

## 0.3.17
- Assistente de primeira execução exibido apenas na primeira vez (não a cada atualização).
- Correção da redação de logs: preserva tipos de argumentos e evita erros de formatação.

## 0.3.16
- Correção no filtro de redação de logs: não quebra especificadores de formato (%d, %s) ao redigir argumentos.

## 0.3.15
- Agendador em background processa publicações com data agendada automaticamente.

## 0.3.14
- Fila de publicação: enfileirar clipes para redes sociais, publicar no YouTube via upload resumável, tentar novamente e cancelar.
- Botão "Publicar" nos cortes renderizados com modal de seleção de conta.

## 0.3.13
- Biblioteca de mídia: listagem visual de arquivos gerados com preview de vídeo/imagem/áudio e filtro por tipo.

## 0.3.12
- Presets de estilo: salvar, aplicar e remover combinações reutilizáveis de estilo/aspecto/resolução (backend + UI).
- Correção: registro da rota de arquivos de mídia (thumbnails) restaurado.

## 0.3.11
- Dashboard com métricas completas: projetos, jobs ativos/concluídos, clipes gerados e uso de armazenamento.

## 0.3.10
- Assistente de primeira execução (wizard) com boas-vindas, configuração de IA, ambiente e conclusão.
- Assistente exibido automaticamente no dashboard até ser marcado como concluído na versão atual.

## 0.3.9
- Editor com transcrição integrada: busca na fala e clique no segmento para ir direto ao momento.
- Editor posiciona o player no início do corte e permite pré-visualizar o render já gerado.
- Sistema de notificações (toasts) para ações de corte, render e geração de cortes.

## 0.3.1
- CI com testes automáticos em cada push/PR.
- Smoke test do executável antes de publicar a release (upload → transcrição → render).
- Logs com rotação, máscara de segredos e relatórios de erro locais.
- Mensagens de erro acionáveis nos jobs.

## 0.3.0
- Conexões sociais com validação real via API (não apenas “token presente”).
- OAuth com PKCE para YouTube, TikTok, Instagram e X, com renovação automática de token.
- Chaves de API e tokens criptografados com DPAPI do Windows.
- Cancelamento cooperativo de jobs em execução, incluindo FFmpeg.

## 0.2.13
- Atualização segura com o app aberto e inicialização em ~3s (build onedir).

## 0.2.11
- Correção da transcrição no executável: assets do faster-whisper e fallback de VAD.

## 0.2.8
- Seleção local de cortes sem chave de IA (transcrição ou energia de áudio).
- Correção de legendas em caminhos com espaços.
