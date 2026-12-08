# CAISSA v0.4.0

Academia de treinamento enxadrístico local.

## Novidades v0.4
Canal oficial padrão, fechamento de conexões SQLite, proteção de Host/origem HTTP, validação FEN mais rigorosa, pular exercícios, tempo de tentativa e atalhos de teclado. Testes HTTP reais e CI Windows/Linux. A base completa e o motor real ainda exigem validação em ambiente de destino.


Navegação separada em Início, Treinar, Progresso e Configurações; atalhos, temas de tabuleiro e aparência clara/escura. O projeto GitHub e o canal de distribuição ainda precisam ser publicados. Consulte PUBLICAR_GITHUB.md no pacote de código-fonte.

# CAISSA v0.2.0 — academia de xadrez local

Aplicativo independente inspirado no Lichess, sem assinatura. Fonte: Lichess Open Database, CC0. Em 02/12/2026, 6.217.718 exercícios. O ZIP inclui seis exemplos reais, não a base integral.

## Windows / instalação ou migração da v0.1
1. Extraia o ZIP. Se já usa a v0.1, feche o servidor, faça uma cópia da pasta e extraia os arquivos novos **por cima da pasta Caissa existente**. Não apague `data/`. Exporte também o progresso em JSON no navegador antes de migrar.
2. Python 3.10+ (https://www.python.org/downloads/). Execute `INICIAR_WINDOWS.bat`; o BAT tenta instalar `zstandard`, necessário para o dump comprimido.
3. O programa abre http://127.0.0.1:8765/ — preserve a porta, navegador e perfil para manter o progresso local. Mantenha a janela do servidor aberta.
4. Clique em Baixar base completa. Reserve pelo menos 10 GB livres (estimativa, pode variar). Atualizar base oficial baixa um novo snapshot, constrói um banco temporário e só substitui o banco antigo após a importação concluir. Evite múltiplas instâncias. Atualizações podem demorar e a troca pode falhar se outro programa estiver segurando o banco.

Linux/macOS: `python3 -m pip install zstandard` e `python3 launcher.py`. Importação manual: `python server.py --import-file /caminho/lichess_db_puzzle.csv.zst` (ou CSV). Download oficial https://database.lichess.org/#puzzles.

## Stockfish
Baixe o binário oficial compatível com seu sistema e CPU em https://stockfishchess.org/download/ (Windows: normalmente x64 AVX2 para Ryzen 7 5825U). Extraia o executável para uma pasta chamada `engine` dentro de Caissa, com nome começando por `stockfish` (por exemplo `stockfish-windows-x86-64-avx2.exe`). Alternativamente, instale `stockfish` no PATH. Em Linux, dê permissão de execução. O aplicativo detecta automaticamente. O botão **Analisar posição inicial** aparece habilitado após concluir um exercício: até três variantes, avaliação na perspectiva do lado a jogar na posição analisada, busca limitada a 5 segundos ou profundidade 18, o que ocorrer primeiro. A análise é opcional, não altera o rating. O binário não está incluído. O motor não é usado para aceitar soluções alternativas além de mate em um, nem para jogar finais livres.

## Treinamento
- Temas múltiplos por união/interseção; nenhum selecionado = misturado. Rating 0–4000; a disponibilidade depende da base original. `knightMove` = primeiro lance da solução com cavalo.
- Sessões aleatórias ou crescentes de 10–200 exercícios, popularidade, temas ocultos, dicas, resposta automática, solução, revisão de erros e favoritos. Alternativas de mate em 1 são aceitas; demais lances seguem a solução oficial. Finais são puzzles de finais, não partidas livres.
- Rating global e por tema começam em 1200 (Elo simplificado K=24); rating de puzzle vem do Lichess. Não equivalem a rating FIDE/Lichess. Qualquer erro ou dica retira o crédito de acerto sem ajuda. Faixa adaptativa usa a menor nota dos temas selecionados (ou rating global) ±200.
- Revisão espaçada: erro volta após 10 min, acertos consecutivos em 1 dia, 3 dias e intervalos multiplicados pelo fator de facilidade, até 180 dias. A fila mostra os exercícios vencidos. Não é FSRS, é um algoritmo simples local.
- Progresso e favoritos em localStorage do navegador; exportação e restauração JSON. A restauração reconstrói os ratings por tema e a fila pelo histórico. Limite de armazenamento do navegador pode exigir exportação periódica. Não há sincronização entre dispositivos.

## Atualizar o programa sem reinstalar
A v0.2 inclui atualizador. Para instalar versões futuras, escolha o ZIP oficial no painel de atualização, clique em Preparar instalação e depois feche/reabra pelo BAT (ou launcher.py). O atualizador valida a versão, rejeita caminhos/arquivos indevidos, faz backup dos arquivos de código em `data/previous-version` e preserva `data/`, banco, favoritos e histórico do navegador. Instale somente código de origem confiável.

Para download pela internet, é necessário um canal de publicação HTTPS confiável. O aplicativo consulta o canal ao abrir e ao clicar em Buscar atualização. O manifesto deve ser JSON:

```json
{"version":"0.4.0","url":"https://SEU-HOST/Caissa_v0.3.zip","sha256":"HASH_SHA256_HEXADECIMAL_DO_ZIP","notes":"Descrição da versão"}
```

O ZIP é verificado por SHA-256 antes de ser preparado; a confiança vem do canal HTTPS escolhido (não é assinatura digital). Use **Salvar canal** no app. Não existe canal hospedado configurado nesta entrega: o ChatGPT não publica futuras versões automaticamente. É preciso publicar o ZIP e manifesto em um host, como GitHub Releases/Pages, e configurar sua URL. `version.json` usa três números. A instalação ocorre ao reabrir o aplicativo. O pacote aceita arquivos do aplicativo na raiz ou dentro da pasta `Caissa`, sem dados pessoais. Em falha durante instalação, tenta restaurar os arquivos antigos. Não substitui dados de usuário. Se um programa recém-instalado tiver erro em execução, restaure os arquivos de `data/previous-version` manualmente após fechar o app.

## Testes e limites
`node test.js`, `node test_training.js`, `python test_server.py`, `python test_updates.py`. Testam regras e linhas da amostra, filtros, ratings/revisão, FEN, atualização e integridade. Stockfish real e banco integral não foram executados neste ambiente; confira localmente. A seleção SQL aleatória no banco integral ainda pode ser lenta; sem benchmark em escala. O banco oficial foi gerado pelo Lichess com Stockfish, não revalidamos todos os milhões de problemas.

## Stockfish 19 e análise livre (v0.5.0)
No Windows, o CAISSA baixa o motor oficial no primeiro início quando não encontra um executável local. O download é separado do pacote do programa (aproximadamente 81 MB), verifica SHA-256 a partir dos metadados da versão oficial e testa o protocolo UCI antes de ativar o motor. Em Configurações, é possível tentar novamente se a instalação falhar. Em outros sistemas, instale Stockfish pelo sistema operacional. Fonte e licença GPLv3: https://github.com/official-stockfish/Stockfish/tree/sf_19. Não redistribuímos o executável no ZIP do CAISSA.
Após finalizar um exercício, abra Análise livre: explore lances legais, volte, restaure a posição e solicite 3, 5, 10, 20 ou todos os lances legais. O modo todos usa MultiPV até 218 variantes e orçamento de 15 segundos; a interface informa quantos lances foram avaliados. A análise não altera o rating. Não é uma prova matemática de que todas as avaliações são perfeitas.

## Base integral automática (v0.6.0)
Na primeira inicialização normal, o CAISSA inicia a importação de todos os exercícios do arquivo oficial atual do Lichess. Os seis exercícios de demonstração continuam disponíveis enquanto o banco é preparado. Reserve pelo menos 15 GB livres. A instalação mostra download, importação, indexação e verificação de integridade. O banco existente só é substituído após sucesso; a atualização do aplicativo não substitui o banco local. Se a instalação falhar, confira o motivo em Configurações e tente novamente. Use `python launcher.py --no-auto-import` para impedir o download automático. Após a importação, a base funciona offline. O número de exercícios depende do snapshot oficial disponível no momento do download.

## Treino visual e contra o relógio (v0.7.0)
Peças vetoriais originais sem dependência externa, arrastar e soltar ou clicar, animação curta, destaque do último lance e marcas de acerto/erro. Após terminar, reveja as tentativas incorretas e cada posição da solução com análise livre, ou repita sem alterar rating. O desafio de 3/5/10 minutos usa até 200 exercícios em dificuldade crescente, sem dicas; conta problemas resolvidos, lances certos e erros, avança automaticamente e guarda resultados e erros para revisão sem alterar ratings de treino. Termina também se os exercícios disponíveis acabarem. A base de demonstração tem somente seis problemas.

## Inicializador Windows (v0.8.0)
Abra `INICIAR_WINDOWS.bat` (ou `Abrir_Caissa.cmd`, distribuído como atalho separado no Release). O painel nativo prepara dependências, aplica atualizações já baixadas, inicia o servidor, abre o navegador padrão e fica minimizado na barra de tarefas. Abra o painel para acompanhar a importação e o motor, reabrir a academia, reiniciar ou encerrar o servidor. O navegador padrão e a porta 8765 foram preservados para manter o progresso local. Fechar apenas a aba do navegador não encerra o servidor; use Encerrar no painel. O inicializador não cria serviço do Windows e não instala Python sozinho. Requer Python 3.10+ com Tcl/Tk. Erros ficam em data/launcher.log. Em Linux e macOS, `python launcher.py` usa o modo terminal.

## CAISSA Desktop e memória local (v0.9.0)
No Windows, o inicializador instala pywebview e abre uma janela nativa WebView2 independente do navegador, com ícone CAISSA e identidade própria na barra de tarefas. Requer Python e Microsoft Edge WebView2 Runtime; se o componente estiver ausente, use o botão Navegador ou instale o runtime oficial. O banco de exercícios (data/puzzles.sqlite), motor (engine/), perfil (data/profile.sqlite), e cache da janela (data/webview/) ficam na instalação e não entram nos pacotes de atualização. O perfil SQLite guarda a revisão atual e anterior, com proteção contra gravações concorrentes; exporte JSON regularmente. Para migrar do navegador antigo, exporte seu progresso antes de atualizar e restaure no CAISSA Desktop. Se o perfil SQLite ainda estiver vazio, abrir o endereço local no navegador antigo importa automaticamente seus dados locais disponíveis. Não apague a pasta anterior. Uma atualização partindo da v0.8 pode precisar fechar e abrir o inicializador uma segunda vez para ativar a nova janela. Não é ainda um instalador EXE independente de Python.

### v0.9.1
O painel de armazenamento mostra o tamanho do banco, motor, perfil e espaço livre real. A gravação mantém um cache de recuperação enquanto uma revisão SQLite está pendente; dados anteriores do navegador são exportáveis se já houver perfil no banco. A janela de progresso exibe a condição da gravação. Não confunda o cache com um backup externo; exporte JSON periodicamente.

### v0.9.2 — downloads sem duplicação
O pacote de atualização já preparado não pode ser baixado novamente. Consultas e downloads concorrentes respeitam a instalação pendente; reinicie o CAISSA. A base instalada só é baixada novamente se houver evidência de snapshot mais recente pelos metadados HTTP oficiais; se não houver informação suficiente, a base existente é preservada. Stockfish instalado ou em instalação não dispara outro download.
