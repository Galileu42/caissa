# Publicação
Repositório: https://github.com/Galileu42/caissa (público).
Na pasta do código execute `PUBLICAR_WINDOWS.bat` após instalar Git para Windows. O script clona o repositório em uma pasta temporária, copia somente os arquivos de código, testa e publica main e a tag v0.4.0. Ele não envia bancos, progresso ou executáveis. Git Credential Manager pode solicitar login. Caso a tag já exista, o script não a sobrescreve.

O release só será criado se os testes e permissões do GitHub Actions permitirem. Canal: https://github.com/Galileu42/caissa/releases/latest/download/manifest.json
