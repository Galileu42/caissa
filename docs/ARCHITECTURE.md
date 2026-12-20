# Arquitetura

CAISSA é um aplicativo local. O servidor HTTP em loopback fornece arquivos e APIs à interface JavaScript; Stockfish é usado via UCI. O perfil sincroniza as preferências e o progresso com SQLite, com backups e revisões. A biblioteca mantém SQLite separado para partidas, índices, análises e anotações; a importação usa lotes e mecanismos de retomada. O banco de partidas pode ficar em outro disco, preservando o perfil.

- `server.py`: backend, importadores, pesquisa e persistência.
- `app.js`: interface, navegação, análise e biblioteca.
- `training.js`: regras pedagógicas, diagnóstico e explicador. `src/study_tools.js` é incorporado ao bundle por `scripts/bundle_study_tools.py`.
- `chess.js`: regras e operações do tabuleiro.
- `engine.py`: integração UCI e Syzygy.
- `launcher.py` e `updates.py`: inicialização, atualização e recuperação do desktop.
- `android/`: aplicativo experimental autônomo ARM64, WebView e backend local.

A raiz permanece compatível com o atualizador de versões anteriores; testes e scripts de desenvolvimento ficam fora do pacote. CI verifica regras, integração Stockfish, fontes, interface, Windows e preparação do Android.

## Próximos passos

Separar módulos monolíticos de forma incremental mantendo os arquivos distribuídos compatíveis; medir consultas com PGN e índices em escala real; homologar o APK em dispositivos físicos; estabelecer chave de assinatura persistente do Android e assinatura independente do manifesto desktop. SHA-256 verifica integridade, não identidade independente do canal. Não remover dados nem alterar o formato sem teste de migração e recuperação.
