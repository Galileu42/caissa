# CAISSA Android — prévia experimental ARM64
Usa a versão do núcleo desktop indicada em version.json, incluindo plano estratégico, profilaxia, candidatos, destaques e precisão por fase. Aplicativo autônomo: Python/SQLite privado, interface WebView local,
Stockfish 19 ARM64 oficial. Sem servidor remoto para as funções locais. Dados preservados em
filesDir/core/data na reinstalação com a mesma assinatura. Downloads grandes são manuais.
Funcionalidades desktop de atualização ZIP, inicialização Windows e instalação de motor
Windows bloqueadas; atualização via APK. Importação usa seletor Android; exportação
usa o seletor de destino, com limite de 16 MiB para blobs, sem limite fixo para PGN via HTTP.
Não há garantia de compatibilidade com armazenamento externo/HD nem de execução em segundo
plano, e o catálogo completo não está incluído no APK. Este é um build debug de teste,
não uma release de produção; testar em dispositivo ARM64 antes de aprovar.
Compilação: JDK 17, Python 3.12, Gradle 8.9, SDK 35, python android/prepare_stockfish.py,
gradle -p android :app:assembleDebug. O código-fonte GPLv3 do binário oficial está
em https://github.com/official-stockfish/Stockfish/tree/sf_19.
