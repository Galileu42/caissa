# Arquitetura
O aplicativo é local: navegador + servidor HTTP em loopback + SQLite para problemas + Stockfish UCI opcional. O progresso permanece no armazenamento do navegador, exportável em JSON. A raiz é mantida plana para permitir atualizar versões 0.2/0.3, cuja lista de arquivos permitidos é fixa. `docs/`, `scripts/`, `tests/` e `.github/` contêm material de desenvolvimento, fora do ZIP de instalação.

## Próximos passos
Migrar o progresso para SQLite com backup e migração; medir consultas de seleção aleatória na base integral; validar com Stockfish real; testes ponta a ponta em Windows; substituir o atualizador por distribuição assinada. Hash SHA-256 verifica integridade, não identidade independente do canal.
