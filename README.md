# CAISSA

Aplicativo local de treino, análise e pesquisa de partidas de xadrez. Para atualizar, abra **Configurações → Atualizações → Buscar atualização**. Consulte a [última distribuição disponível](https://github.com/Galileu42/caissa/releases/latest). As bases de partidas e o Stockfish são componentes separados.

## Versão 1.50.29

- **Workspace de análise:** barra de avaliação unificada para partidas, variantes, análise em tempo real e análise livre. Cores acompanham a orientação do tabuleiro, valor sempre na perspectiva das brancas, mate e ausência de avaliação explícitos; posições em análise recebem progresso provisório.
- **Abertura jogada:** nome e ECO reconhecidos offline pelo trecho mais profundo compatível com as 3.865 linhas existentes, incluindo transposições comuns verificadas por posição. A classificação permanece associada à partida original durante a exploração; FEN sem histórico não recebe uma abertura presumida.
- **Organização e foco:** lances, variantes, lance selecionado, explicador, resumo e ferramentas complementares em ordem de uso e seções recolhíveis. Barra ocultável com preferência local e modo foco reversível; carregar PGN sem aguardar análise completa. Ajustes para telas estreitas.
- Não altera bases, avaliações salvas, anotações, rating nem arquivos PGN.

## Versão 1.50.28

- **Caderno de anotações na análise:** comentário geral de até 100 mil caracteres e observação de até 50 mil por posição/lance, inclusive variantes e posições avulsas. Salvamento automático local com revisão otimista, rascunho local, botão de salvar, lista e exportação TXT. Anotações são independentes da árvore PGN e integram o backup da biblioteca; o filtro de partidas anotadas reconhece o caderno. Restauração não sobrescreve notas atuais.
- **Inteligência estratégica:** diagnóstico de ilhas de peões, peões isolados sob pressão e par de bispos; identifica trocas verificadas que levam a finais de peões e apresenta fatores de avaliação sem presumir vitória.
- Esquema aditivo SQLite, sem reescrever partidas e estudos existentes.

## Versão 1.50.27

- **Profilaxia ampliada:** compara todas as respostas legais imediatas após os candidatos de mesma profundidade, identificando avanços de peões passados, rupturas e entradas na sétima fileira que ficam impedidos. Não presume intenção ou segurança de outras respostas.
- **Biblioteca:** prévia interativa do tabuleiro carregada sob demanda, com navegação e abertura da análise no lance selecionado; índice de resultado criado pelo worker existente, sem reescrever partidas.
- **Revisão:** até três perdas relevantes por cor, ordenadas por expectativa de resultado e com acesso direto ao lance; exclui lances forçados e provisórios.
- **Treinamento:** novos exercícios de bloqueio, tensão de peões e pressão por coluna semiaberta. Sem mudança de rating ou preferências.

## Versão 1.50.26

- Biblioteca e buscas de posição: placar explícito, nomes separados por cor, Elo/ECO e estado de estudo quando disponíveis; resultado também no cabeçalho da análise e nas transmissões.
- Filtro de resultado visível com distinção entre vitória das brancas, vitória das pretas, empate e ausência de resultado. Seleção da página pode ser desmarcada; cartões e exportação PGN adaptados a telas estreitas.
- Nenhuma migração ou alteração de partidas, anotações e preferências.

## Versão 1.50.25

- **Profilaxia em colunas abertas:** identifica uma interposição que interrompe a linha direta de uma torre inimiga, verifica captura e recaptura legais e acompanha a concentração posterior de torres na mesma coluna.
- Caso histórico verificado: Karpov–Unzicker, Nice 1974, 24.Ba7 e 26.Rea1, comparado à [anotação de Karpov, traduzida por Douglas Griffin](https://dgriffinchess.wordpress.com/wp-content/uploads/2021/09/karpov-unzicker-21st-olympiad-nice-1974.pdf). A referência verifica o motivo estratégico específico, não a força geral do explicador nem uma recomendação independente do Stockfish. Testes invertidos e negativos.

## Versão 1.50.24

- **Planos em sequência:** identifica manobras da mesma peça, bloqueios que persistem após respostas adversárias, rupturas com alvos concretos e possíveis compensações posicionais. Usa até 10 meios-lances legais da variante, sem presumir intenção, causalidade da avaliação ou previsão de longo prazo.
- **Treino direcionado:** quando há pelo menos cinco exercícios distintos de um tema e precisão inferior a 80%, prioriza até três temas com maior dificuldade dentro da habilidade recomendada; mostra os acertos que sustentam a escolha.
- **Interface:** preserva os detalhes abertos e o foco durante a atualização da mesma posição, inclusive na análise livre. Simplifica a listagem de peças não desenvolvidas.
- **Auditoria do acervo:** script de verificação somente leitura, com CPU por consulta, verificação SQLite opcional e amostra determinística de PGNs legais, inclusive PGNs compartilhados. Execute `python scripts/benchmark_real_library.py caminho/games.sqlite --quick-check --verify-sample 500` (python-chess necessário para a amostra). Uma amostra não certifica o acervo inteiro nem a origem oficial das partidas.
- Testes de manobras, cores invertidas, bloqueios, ruptura, linhas curtas/inválidas e seleção de temas; auditoria independente de posições e partidas clássicas no CI. Nenhuma migração de dados.

## Versão 1.50.23

- Explicador com áreas distintas para o lance efetivamente jogado, recomendação atual e diagnóstico da posição. Identificação explícita de cor, número de lance e estado da avaliação; as ações e os detalhes ficam associados à área relevante.
- A recomendação aparece antes do diagnóstico detalhado. A interface preserva a análise estratégica e os destaques, com adaptação a telas menores e aos temas claro e escuro.

## Versão 1.50.22

- **Plano estratégico e profilaxia:** o explicador compara respostas legais concretas depois dos lances candidatos; identifica avanço bloqueado, contestação por captura e restrição de uma peça específica. Distingue esses efeitos de avaliações ou intenções não demonstráveis.
- **Compreensão posicional:** bloqueio de peões passados, postos avançados potenciais, pressão por colunas semiabertas e ganho de alcance geométrico. Destaca as casas relevantes no tabuleiro. Não simula lances ilegais trocando artificialmente o lado a jogar para calcular mobilidade.
- Testes com posições de referência de ambas as cores e verificação independente de contrajogo em posições geradas. As explicações não são uma atribuição causal do Stockfish nem uma anotação de grande mestre.

## Versão 1.50.21

- Explicador: até três opções legais comparadas na mesma posição, diferença de avaliação apenas em buscas de mesma profundidade e indicadores de restrição/capturas legais. Destaques das casas citadas, acionados a pedido, em análise livre e revisão.
- Revisão: precisão por fase e acesso direto ao erro mais relevante de cada cor. Exclui lances forçados e avaliações provisórias; a fase é uma estimativa.
- Treino adaptativo: seleciona o registro mais recente mesmo se o histórico importado estiver fora de ordem. Perfil: preserva a última revisão válida após recuperar um arquivo corrompido.
- Acervo: descarta apenas o temporário histórico com MD5 inválido e evita consulta duplicada de espaço quando o banco está na mesma pasta. Nenhuma migração de dados.

## Versão 1.50.20

- **Sons das peças:** em Configurações → Aparência, escolha A · Madeira seca ou B · Madeira encorpada, escute uma prévia de movimento/captura e ajuste o volume. As gravações reais funcionam offline e a preferência é salva automaticamente. O estilo retrô permanece disponível. O botão de prévia não altera a preferência de som ativado/desativado.
- **Créditos dos sons:** [Piece Placement](https://freesound.org/people/el_boss/sounds/546119/) e [Piece Capture](https://freesound.org/people/el_boss/sounds/546120/), por el_boss (Freesound), [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). A e B foram recortadas e editadas; roque e promoção combinam gravações de colocação de peças. Não são arquivos do Chess.com.

## Versão 1.50.19

- **Áudio:** impactos curtos e variados, com transientes de contato e ressonância amortecida de madeira. Captura, roque e promoção usam contatos distintos; os sons continuam offline, com volume, estilos e mudo configuráveis.
- **Explicador:** três seções independentes para o lance jogado, posição atual e melhor lance agora. A posição descreve tensões, capturas legais, peças expostas, centro, estrutura, atividade e segurança dos reis. A recomendação usa somente variantes legais da posição atual, sem confundir o melhor lance anterior com a próxima jogada.

## Versão 1.50.18

- **Explicador:** textos naturais em português mostram o lance jogado, a resposta adversária, a alternativa e os efeitos concretos nas variantes (material, desenvolvimento, centro, estrutura de peões e segurança dos reis). Quando faltam evidências, a explicação não inventa uma causa. Na análise livre e ao vivo, dois resultados consecutivos concluídos na mesma profundidade permitem comparar os lances sem alterar a classificação salva da partida.

## Versão 1.50.17

- **Windows:** o ícone do cavalo e a identidade do CAISSA são associados à janela nativa e ao atalho, inclusive para a fixação na barra de tarefas. Após atualizar, remova e fixe novamente um atalho antigo que ainda mostre o ícone do Python.
- **Promoção:** quatro peças visuais aparecem na própria coluna de chegada do peão, com a ordem adaptada à orientação do tabuleiro. Clique na peça ou use Escape para cancelar. Disponível no treino, análise livre e variantes de revisão.

## Versão 1.50.15

- **Lumbra:** pausar o envio local preserva o arquivo parcial, inclusive após fechar o CAISSA. Selecione novamente o mesmo arquivo e clique em **Conferir e retomar envio**. O navegador compara SHA-256 de cada bloco previamente recebido antes de continuar a partir do último byte. Se o arquivo for diferente, o parcial não é sobrescrito; **Reiniciar envio** exige confirmação. A leitura direta do disco continua disponível e evita a cópia temporária.
- Importações sem nenhuma partida válida agora mostram erro, enquanto a reimportação de partidas já presentes pode terminar normalmente. Após uma falha, o arquivo preparado permanece disponível. Lotes já gravados permanecem no acervo; a importação Lumbra ainda relê o PGN e ignora duplicatas.
- Novas importações de torneios também rejeitam cabeçalhos de evento ausente ou genérico e partidas pessoais explicitamente identificadas. Isso não certifica homologação FIDE; registros antigos não são apagados e alguns eventos históricos sem nome poderão ficar de fora.

## Versão 1.50.14

- A revisão de partidas e a exploração de variantes usam os mesmos critérios para destacar um lance. Abaixo da profundidade 14 em uma das duas posições, a classificação é provisória. A marca de lance brilhante exige profundidade mínima de 18, comparação com alternativas, captura da peça jogada e compensação indicada na variante. Esses limites são critérios do treinador e não garantem a correção da busca.
- A reabertura de uma análise conserva a sequência de perdas usada para reconhecer uma oportunidade perdida. O mate concluído mostra quem venceu, inclusive quando as pretas dão mate.
- Os botões do plano de treino abrem a atividade sugerida. Sem uma segunda habilidade com amostra suficiente, o plano oferece revisão de erros pendentes ou, quando não há erros, prática de finais.

## Versão 1.50.13

- Os arquivos mensais do Lichess e o ZIP histórico do Figshare retomam a importação a partir do último lote confirmado. Depois de uma interrupção, retome a fila ou escolha **Retomar importação** no histórico. O Caissa confere o arquivo e volta a descompactá-lo até o ponto salvo.
- A base de exercícios pode continuar downloads parciais quando a fonte confirma o tamanho e a versão. O arquivo completo é conferido antes de ser reutilizado.
- A lista de partidas busca os IDs da página antes de carregar os detalhes. Contadores por pasta e um índice de assinaturas repetidas são construídos em segundo plano na primeira abertura. [Veja os testes com dados reais e sintéticos](https://github.com/Galileu42/caissa/blob/v1.50.13/docs/BENCHMARK_1.50.13.md).
- Em **Partidas → Baixar partidas → Armazenamento e HD externo**, escolha uma pasta existente e clique em **Usar outro disco na próxima abertura**. Feche o Caissa e reabra pelo iniciador. Mantenha o HD conectado. A transferência confere o banco, preserva a origem e mantém perfil, preferências e exercícios no computador. Se o disco faltar ou for trocado, reconecte o original no mesmo caminho.

## Versão 1.50.12

- O leitor do Figshare mantém cabeçalhos, lances e resultados juntos mesmo quando o PGN original contém linhas vazias extras. Uma importação vazia não aparece como concluída.
- Se o Caissa pedir nova verificação de uma importação anterior, abra **Partidas → Baixar partidas → Acervo histórico** e inicie a importação. O aplicativo mantém seus estudos e ignora registros idênticos. Se o download direto falhar, a opção **Instalar pacote ZIP alternativo** usa a mesma edição do acervo.
- A busca em **Partidas**, as sugestões e a exportação em lote usam as fontes do acervo de torneios. Os PGNs pessoais continuam acessíveis na Academia. A análise mostra a procedência do registro. A seção **Ver fontes e períodos** informa também as datas ausentes.
- As novas importações excluem simultâneas identificadas e partidas avulsas reconhecíveis pelos cabeçalhos. O filtro não garante que cada torneio seja homologado pela FIDE. Nenhum registro antigo é apagado.
- A importação Lumbra verifica os nomes dos PGNs dentro de ZIP e 7z antes de inserir o primeiro lote. O arquivo original precisa ser obtido pelo usuário na [página oficial](https://lumbrasgigabase.com/en/download-area-en/) conforme os termos da fonte.

### Teste local da base histórica

No código-fonte, com Python 3.12 e python-chess instalados, execute o comando abaixo com o caminho do [ZIP histórico verificado](https://github.com/Galileu42/caissa/releases/tag/data-historical-v1).

```sh
python scripts/benchmark_figshare.py figshare-4276523-v1.zip --records 10000
```

O teste confere o SHA-256, lê os primeiros registros do PGN em um banco temporário, repete a importação, indexa as posições e mede consultas. Em 17/12/2026, em Linux x86-64 com CPU AMD EPYC 9V74 e Python 3.12.16, a amostra de 10.000 registros produziu 8.822 partidas, 1.178 exclusões e zero inclusões na segunda leitura. A primeira importação levou 27,0 s e a indexação levou 38,5 s. A consulta agrupada levou 0,087 s. O SQLite ocupou 64.245.760 bytes. Esses resultados se limitam à amostra e ao equipamento do teste.

## Versão 1.50.11

- Corrigida a falha de inicialização que deixava o tabuleiro vazio.
- Em **Partidas**, selecione um jogador e abra **Filtros avançados → Perfil do jogador → Exportar relatório de preparação (CSV)**. O relatório usa a fonte, o torneio exato, os anos, a cor e a identidade selecionados na consulta. Outros filtros da lista ficam de fora. O arquivo usa UTF-8 com BOM e ponto e vírgula.
- O resumo conta registros, inclusive possíveis duplicatas. A pontuação considera só resultados conhecidos. Por cor, a lista mostra até 20 códigos ECO e 15 adversários. A amostra anual conta os registros com Elo informado.
- Na análise, o treinador compara as duas variantes na mesma profundidade, até quatro meios-lances. O modo automático mostra mais detalhes a partir de 1600 no rating tático local. Os modos simples e detalhado continuam disponíveis.
- Na área de armazenamento, a revisão manual sinaliza registros do mesmo ano com datas diferentes ou parciais, mesma assinatura e ao menos 12 meios-lances. A consulta preserva partidas e estudos.

## Histórico da versão 0.4.0

Canal oficial padrão, fechamento de conexões SQLite, proteção de Host/origem HTTP, validação FEN mais rigorosa, pular exercícios, tempo de tentativa e atalhos de teclado. Testes HTTP reais e CI Windows/Linux. A base completa e o motor real ainda exigem validação em ambiente de destino.


Navegação separada em Início, Treinar, Progresso e Configurações; atalhos, temas de tabuleiro e aparência clara/escura.

## Histórico da versão 0.2.0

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

## CAISSA 1.0 — redesign do estúdio
Tabuleiro com as 32 peças na posição inicial, análise livre mesmo sem puzzle, inversão da perspectiva, sons opcionais, dois conjuntos vetoriais, destaque de xeque, painel lateral de sessão, histórico visual de acertos e erros, sequência de dias e meta móvel de 70 tentativas/7 dias. Barra de avaliação (perspectiva das brancas) e seta do melhor lance são exibidas após análise do Stockfish. A meta é fixa nesta versão. As peças são incorporadas a app.js para compatibilidade com o atualizador antigo, sem downloads adicionais.

### Licenças de arte das peças (somente os SVGs incorporados)
- Cburnett, Colin M. L. Burnett: https://github.com/lichess-org/lila/tree/master/public/piece/cburnett — GPL-2.0-or-later conforme https://github.com/lichess-org/lila/blob/master/COPYING.md; fonte SVG incorporada sem alterar os caminhos. O texto da GPLv2 segue abaixo.
- Chessnut, Alexis Luengas: https://github.com/LexLuengas/chessnut-pieces e https://github.com/lichess-org/lila/tree/master/public/piece/chessnut — Apache-2.0. O texto integral da licença segue abaixo. Nenhuma peça proprietária do Chess.com foi copiada.

### GPLv2 (arte Cburnett)
```text

 Note that the only valid version of the GPL as far as this project
 is concerned is _this_ particular version of the license (ie v2, not
 v2.2 or v3.x or whatever), unless explicitly otherwise stated.

 HOWEVER, in order to allow a migration to GPLv3 if that seems like
 a good idea, I also ask that people involved with the project make
 their preferences known. In particular, if you trust me to make that
 decision, you might note so in your copyright message, ie something
 like

	This file is licensed under the GPL v2, or a later version
	at the discretion of Linus.

  might avoid issues. But we can also just decide to synchronize and
  contact all copyright holders on record if/when the occasion arises.

			Linus Torvalds

----------------------------------------

		    GNU GENERAL PUBLIC LICENSE
		       Version 2, June 1991

 Copyright (C) 1989, 1991 Free Software Foundation, Inc.,
 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA
 Everyone is permitted to copy and distribute verbatim copies
 of this license document, but changing it is not allowed.

			    Preamble

  The licenses for most software are designed to take away your
freedom to share and change it.  By contrast, the GNU General Public
License is intended to guarantee your freedom to share and change free
software--to make sure the software is free for all its users.  This
General Public License applies to most of the Free Software
Foundation's software and to any other program whose authors commit to
using it.  (Some other Free Software Foundation software is covered by
the GNU Lesser General Public License instead.)  You can apply it to
your programs, too.

  When we speak of free software, we are referring to freedom, not
price.  Our General Public Licenses are designed to make sure that you
have the freedom to distribute copies of free software (and charge for
this service if you wish), that you receive source code or can get it
if you want it, that you can change the software or use pieces of it
in new free programs; and that you know you can do these things.

  To protect your rights, we need to make restrictions that forbid
anyone to deny you these rights or to ask you to surrender the rights.
These restrictions translate to certain responsibilities for you if you
distribute copies of the software, or if you modify it.

  For example, if you distribute copies of such a program, whether
gratis or for a fee, you must give the recipients all the rights that
you have.  You must make sure that they, too, receive or can get the
source code.  And you must show them these terms so they know their
rights.

  We protect your rights with two steps: (1) copyright the software, and
(2) offer you this license which gives you legal permission to copy,
distribute and/or modify the software.

  Also, for each author's protection and ours, we want to make certain
that everyone understands that there is no warranty for this free
software.  If the software is modified by someone else and passed on, we
want its recipients to know that what they have is not the original, so
that any problems introduced by others will not reflect on the original
authors' reputations.

  Finally, any free program is threatened constantly by software
patents.  We wish to avoid the danger that redistributors of a free
program will individually obtain patent licenses, in effect making the
program proprietary.  To prevent this, we have made it clear that any
patent must be licensed for everyone's free use or not licensed at all.

  The precise terms and conditions for copying, distribution and
modification follow.

		    GNU GENERAL PUBLIC LICENSE
   TERMS AND CONDITIONS FOR COPYING, DISTRIBUTION AND MODIFICATION

  0. This License applies to any program or other work which contains
a notice placed by the copyright holder saying it may be distributed
under the terms of this General Public License.  The "Program", below,
refers to any such program or work, and a "work based on the Program"
means either the Program or any derivative work under copyright law:
that is to say, a work containing the Program or a portion of it,
either verbatim or with modifications and/or translated into another
language.  (Hereinafter, translation is included without limitation in
the term "modification".)  Each licensee is addressed as "you".

Activities other than copying, distribution and modification are not
covered by this License; they are outside its scope.  The act of
running the Program is not restricted, and the output from the Program
is covered only if its contents constitute a work based on the
Program (independent of having been made by running the Program).
Whether that is true depends on what the Program does.

  1. You may copy and distribute verbatim copies of the Program's
source code as you receive it, in any medium, provided that you
conspicuously and appropriately publish on each copy an appropriate
copyright notice and disclaimer of warranty; keep intact all the
notices that refer to this License and to the absence of any warranty;
and give any other recipients of the Program a copy of this License
along with the Program.

You may charge a fee for the physical act of transferring a copy, and
you may at your option offer warranty protection in exchange for a fee.

  2. You may modify your copy or copies of the Program or any portion
of it, thus forming a work based on the Program, and copy and
distribute such modifications or work under the terms of Section 1
above, provided that you also meet all of these conditions:

    a) You must cause the modified files to carry prominent notices
    stating that you changed the files and the date of any change.

    b) You must cause any work that you distribute or publish, that in
    whole or in part contains or is derived from the Program or any
    part thereof, to be licensed as a whole at no charge to all third
    parties under the terms of this License.

    c) If the modified program normally reads commands interactively
    when run, you must cause it, when started running for such
    interactive use in the most ordinary way, to print or display an
    announcement including an appropriate copyright notice and a
    notice that there is no warranty (or else, saying that you provide
    a warranty) and that users may redistribute the program under
    these conditions, and telling the user how to view a copy of this
    License.  (Exception: if the Program itself is interactive but
    does not normally print such an announcement, your work based on
    the Program is not required to print an announcement.)

These requirements apply to the modified work as a whole.  If
identifiable sections of that work are not derived from the Program,
and can be reasonably considered independent and separate works in
themselves, then this License, and its terms, do not apply to those
sections when you distribute them as separate works.  But when you
distribute the same sections as part of a whole which is a work based
on the Program, the distribution of the whole must be on the terms of
this License, whose permissions for other licensees extend to the
entire whole, and thus to each and every part regardless of who wrote it.

Thus, it is not the intent of this section to claim rights or contest
your rights to work written entirely by you; rather, the intent is to
exercise the right to control the distribution of derivative or
collective works based on the Program.

In addition, mere aggregation of another work not based on the Program
with the Program (or with a work based on the Program) on a volume of
a storage or distribution medium does not bring the other work under
the scope of this License.

  3. You may copy and distribute the Program (or a work based on it,
under Section 2) in object code or executable form under the terms of
Sections 1 and 2 above provided that you also do one of the following:

    a) Accompany it with the complete corresponding machine-readable
    source code, which must be distributed under the terms of Sections
    1 and 2 above on a medium customarily used for software interchange; or,

    b) Accompany it with a written offer, valid for at least three
    years, to give any third party, for a charge no more than your
    cost of physically performing source distribution, a complete
    machine-readable copy of the corresponding source code, to be
    distributed under the terms of Sections 1 and 2 above on a medium
    customarily used for software interchange; or,

    c) Accompany it with the information you received as to the offer
    to distribute corresponding source code.  (This alternative is
    allowed only for noncommercial distribution and only if you
    received the program in object code or executable form with such
    an offer, in accord with Subsection b above.)

The source code for a work means the preferred form of the work for
making modifications to it.  For an executable work, complete source
code means all the source code for all modules it contains, plus any
associated interface definition files, plus the scripts used to
control compilation and installation of the executable.  However, as a
special exception, the source code distributed need not include
anything that is normally distributed (in either source or binary
form) with the major components (compiler, kernel, and so on) of the
operating system on which the executable runs, unless that component
itself accompanies the executable.

If distribution of executable or object code is made by offering
access to copy from a designated place, then offering equivalent
access to copy the source code from the same place counts as
distribution of the source code, even though third parties are not
compelled to copy the source along with the object code.

  4. You may not copy, modify, sublicense, or distribute the Program
except as expressly provided under this License.  Any attempt
otherwise to copy, modify, sublicense or distribute the Program is
void, and will automatically terminate your rights under this License.
However, parties who have received copies, or rights, from you under
this License will not have their licenses terminated so long as such
parties remain in full compliance.

  5. You are not required to accept this License, since you have not
signed it.  However, nothing else grants you permission to modify or
distribute the Program or its derivative works.  These actions are
prohibited by law if you do not accept this License.  Therefore, by
modifying or distributing the Program (or any work based on the
Program), you indicate your acceptance of this License to do so, and
all its terms and conditions for copying, distributing or modifying
the Program or works based on it.

  6. Each time you redistribute the Program (or any work based on the
Program), the recipient automatically receives a license from the
original licensor to copy, distribute or modify the Program subject to
these terms and conditions.  You may not impose any further
restrictions on the recipients' exercise of the rights granted herein.
You are not responsible for enforcing compliance by third parties to
this License.

  7. If, as a consequence of a court judgment or allegation of patent
infringement or for any other reason (not limited to patent issues),
conditions are imposed on you (whether by court order, agreement or
otherwise) that contradict the conditions of this License, they do not
excuse you from the conditions of this License.  If you cannot
distribute so as to satisfy simultaneously your obligations under this
License and any other pertinent obligations, then as a consequence you
may not distribute the Program at all.  For example, if a patent
license would not permit royalty-free redistribution of the Program by
all those who receive copies directly or indirectly through you, then
the only way you could satisfy both it and this License would be to
refrain entirely from distribution of the Program.

If any portion of this section is held invalid or unenforceable under
any particular circumstance, the balance of the section is intended to
apply and the section as a whole is intended to apply in other
circumstances.

It is not the purpose of this section to induce you to infringe any
patents or other property right claims or to contest validity of any
such claims; this section has the sole purpose of protecting the
integrity of the free software distribution system, which is
implemented by public license practices.  Many people have made
generous contributions to the wide range of software distributed
through that system in reliance on consistent application of that
system; it is up to the author/donor to decide if he or she is willing
to distribute software through any other system and a licensee cannot
impose that choice.

This section is intended to make thoroughly clear what is believed to
be a consequence of the rest of this License.

  8. If the distribution and/or use of the Program is restricted in
certain countries either by patents or by copyrighted interfaces, the
original copyright holder who places the Program under this License
may add an explicit geographical distribution limitation excluding
those countries, so that distribution is permitted only in or among
countries not thus excluded.  In such case, this License incorporates
the limitation as if written in the body of this License.

  9. The Free Software Foundation may publish revised and/or new versions
of the General Public License from time to time.  Such new versions will
be similar in spirit to the present version, but may differ in detail to
address new problems or concerns.

Each version is given a distinguishing version number.  If the Program
specifies a version number of this License which applies to it and "any
later version", you have the option of following the terms and conditions
either of that version or of any later version published by the Free
Software Foundation.  If the Program does not specify a version number of
this License, you may choose any version ever published by the Free Software
Foundation.

  10. If you wish to incorporate parts of the Program into other free
programs whose distribution conditions are different, write to the author
to ask for permission.  For software which is copyrighted by the Free
Software Foundation, write to the Free Software Foundation; we sometimes
make exceptions for this.  Our decision will be guided by the two goals
of preserving the free status of all derivatives of our free software and
of promoting the sharing and reuse of software generally.

			    NO WARRANTY

  11. BECAUSE THE PROGRAM IS LICENSED FREE OF CHARGE, THERE IS NO WARRANTY
FOR THE PROGRAM, TO THE EXTENT PERMITTED BY APPLICABLE LAW.  EXCEPT WHEN
OTHERWISE STATED IN WRITING THE COPYRIGHT HOLDERS AND/OR OTHER PARTIES
PROVIDE THE PROGRAM "AS IS" WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESSED
OR IMPLIED, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE.  THE ENTIRE RISK AS
TO THE QUALITY AND PERFORMANCE OF THE PROGRAM IS WITH YOU.  SHOULD THE
PROGRAM PROVE DEFECTIVE, YOU ASSUME THE COST OF ALL NECESSARY SERVICING,
REPAIR OR CORRECTION.

  12. IN NO EVENT UNLESS REQUIRED BY APPLICABLE LAW OR AGREED TO IN WRITING
WILL ANY COPYRIGHT HOLDER, OR ANY OTHER PARTY WHO MAY MODIFY AND/OR
REDISTRIBUTE THE PROGRAM AS PERMITTED ABOVE, BE LIABLE TO YOU FOR DAMAGES,
INCLUDING ANY GENERAL, SPECIAL, INCIDENTAL OR CONSEQUENTIAL DAMAGES ARISING
OUT OF THE USE OR INABILITY TO USE THE PROGRAM (INCLUDING BUT NOT LIMITED
TO LOSS OF DATA OR DATA BEING RENDERED INACCURATE OR LOSSES SUSTAINED BY
YOU OR THIRD PARTIES OR A FAILURE OF THE PROGRAM TO OPERATE WITH ANY OTHER
PROGRAMS), EVEN IF SUCH HOLDER OR OTHER PARTY HAS BEEN ADVISED OF THE
POSSIBILITY OF SUCH DAMAGES.

		     END OF TERMS AND CONDITIONS

	    How to Apply These Terms to Your New Programs

  If you develop a new program, and you want it to be of the greatest
possible use to the public, the best way to achieve this is to make it
free software which everyone can redistribute and change under these terms.

  To do so, attach the following notices to the program.  It is safest
to attach them to the start of each source file to most effectively
convey the exclusion of warranty; and each file should have at least
the "copyright" line and a pointer to where the full notice is found.

    <one line to give the program's name and a brief idea of what it does.>
    Copyright (C) <year>  <name of author>

    This program is free software; you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation; either version 2 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License along
    with this program; if not, write to the Free Software Foundation, Inc.,
    51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.

Also add information on how to contact you by electronic and paper mail.

If the program is interactive, make it output a short notice like this
when it starts in an interactive mode:

    Gnomovision version 69, Copyright (C) year name of author
    Gnomovision comes with ABSOLUTELY NO WARRANTY; for details type `show w'.
    This is free software, and you are welcome to redistribute it
    under certain conditions; type `show c' for details.

The hypothetical commands `show w' and `show c' should show the appropriate
parts of the General Public License.  Of course, the commands you use may
be called something other than `show w' and `show c'; they could even be
mouse-clicks or menu items--whatever suits your program.

You should also get your employer (if you work as a programmer) or your
school, if any, to sign a "copyright disclaimer" for the program, if
necessary.  Here is a sample; alter the names:

  Yoyodyne, Inc., hereby disclaims all copyright interest in the program
  `Gnomovision' (which makes passes at compilers) written by James Hacker.

  <signature of Ty Coon>, 1 April 1989
  Ty Coon, President of Vice

This General Public License does not permit incorporating your program into
proprietary programs.  If your program is a subroutine library, you may
consider it more useful to permit linking proprietary applications with the
library.  If this is what you want to do, use the GNU Lesser General
Public License instead of this License.

```

### Apache 2.0 (arte Chessnut)
```text

                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

   TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

   1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

   2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

   3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

   4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

   5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

   6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

   7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

   8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

   9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

   END OF TERMS AND CONDITIONS

   APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

   Copyright [yyyy] [name of copyright owner]

   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.

```

### v1.0.1 — Chessnut por padrão
Chessnut é o conjunto padrão para perfis sem escolha registrada. A preferência existente é preservada; altere em Configurações → Conjunto de peças para escolher Cburnett ou Chessnut. A seleção permanece armazenada no perfil local.

### v1.0.2 — Madeira medieval
Novo preset em Configurações: tabuleiro de madeira com veios verticais gerados por SVG e 12 peças originais com acabamento de marfim e carvão, sombreamento e detalhes de gravação. Tabuleiro e peças também podem ser escolhidos separadamente. Chessnut permanece padrão. O preset é persistido no perfil SQLite; todos os elementos funcionam offline e não foram copiados do Chess.com.

### v1.1.0 — Galeria de aparência
18 tabuleiros, 7 conjuntos de peças (126 combinações). Prévia de cada opção usando os SVGs reais e o mesmo esquema de cores/textura; prévia grande da posição inicial. Selecionar na galeria não altera o perfil até clicar em Aplicar combinação. Também é possível usar seletores diretos, cancelar a prévia, voltar ao padrão ou aplicar o preset medieval. Todas as opções são locais e offline.

Novos SVGs de terceiros, sem alteração de caminhos:
- Merida — Armando Hernandez Marroquin, GPLv2+ (texto integral acima), https://github.com/lichess-org/lila/tree/master/public/piece/merida
- Fantasy, Celtic, Spatial — Maurizio Monge, MIT, https://github.com/maurimo/chess-art e https://github.com/lichess-org/lila/tree/master/public/piece
- Licenças confirmadas em https://github.com/lichess-org/lila/blob/master/COPYING.md

Licença MIT (arte de Maurizio Monge):
```text
MIT License

Copyright (c) Maurizio Monge

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

```

### v1.2.0 — Coleção ampliada de peças
22 conjuntos completos (264 SVGs), 18 tabuleiros e 396 combinações. Busca por nome/descrição e filtro por categoria. Todas as peças são incorporadas ao aplicativo para uso offline. Chessnut continua sendo o padrão e as preferências existentes são preservadas.

Créditos dos novos conjuntos (SVGs originais, sem modificações de caminhos; a incorporação em JSON/data URI não altera o desenho):

| Conjunto | Autor | Licença | Fonte |
|---|---|---|---|
| Shapes | flugsio | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/shapes) |
| RhosGFX | RhosGFX | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/rhosgfx) |
| Kiwen Suwi | neverRare | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/kiwen-suwi) |
| Papercut | Nikolay Anzarov | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/papercut) |
| Totoy | Kosal Sen | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/totoy) |
| Staunty | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/staunty) |
| Maestro | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/maestro) |
| California | Jerry S. | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/california) |
| Tatiana | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/tatiana) |
| Cardinal | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/cardinal) |
| Anarcandy | caderek | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/anarcandy) |
| Fresca | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/fresca) |
| Gioco | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/gioco) |
| Dubrovny | sadsnake1 | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/dubrovny) |
| Caliente | avi | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/caliente) |

Fonte da informação de licenças: https://github.com/lichess-org/lila/blob/master/COPYING.md. Os conjuntos CC BY-NC-SA são disponibilizados apenas para uso não comercial; se o CAISSA passar a ser comercializado, será necessário removê-los ou obter autorização dos titulares. A licença de cada arte permanece a original. Não incluídos nesta versão: Mono, Firi e Monarchy (arquivos não encontrados nos caminhos consultados), modelos sem licença de redistribuição verificada ou conjuntos proprietários de terceiros.

### v1.3.0 — Estúdio de treino
Arraste transparente por eventos de ponteiro (mouse/toque), métricas ao vivo, feedback animado e navegação com movimento reduzido respeitado. Rating local Elo com K 40 nas primeiras 30 tentativas avaliadas, 28 até 100 e 20 depois. Só a primeira exposição em treino avaliado altera rating; revisões e favoritos atualizam a fila sem inflar o rating. Métricas incluem tempo decorrido, precisão, lances certos/errados (novos registros), sequências e evolução. A classificação por nível é uma escala interna, não equivalente a rating FIDE ou de partidas. Problemas ilimitados usam lotes de 40 com exclusão dos últimos 200 IDs e deduplicação de toda a sessão; filtros muito restritos ou lote sem novos problemas encerram a sessão, sem loop. Temas agrupados, pesquisa sem acentos, chips e ordenação. Novo ICO com nome versionado para invalidar cache. O tempo mede duração total do exercício, não somente tempo ativo de cálculo. Banco e perfil existentes preservados.

### v1.3.1 — Fluxo contínuo robusto
No modo ilimitado, a consulta usa paginação por cursor (rating e ID para dificuldade crescente; ID com ponto de início aleatório e uma volta completa para a opção aleatória). Assim não depende de repetir sorteios nem de uma lista de exclusão limitada. A ordem por ID não é um sorteio uniforme independente. Os filtros permanecem fixos até iniciar outra sessão. A animação de soltar uma peça não repete o deslocamento já feito pelo cursor. Revisões sem rating também são preservadas ao reconstruir habilidades de backups.

### v1.3.2
Ajuste do teste de navegação do treino contínuo para aguardar o rótulo da sessão sem avaliar código na página, preservando a política de segurança CSP.

### v1.3.3 — Conjuntos personalizados
Em Configurações → Aparência → Peças, importe um JSON `caissa-pieces-v1` com `name` e `pieces` (as 12 chaves PNBRQKpnbrqk; data URIs PNG/WebP, 16–512 px por dimensão, até 1,6 MB). A importação valida e decodifica todas as imagens antes de aplicar, preserva o tabuleiro e guarda o conjunto no perfil local, inclusive em backups JSON. Há um slot personalizado substituível, disponível na galeria de prévias e no seletor direto. Os 22 conjuntos integrados e o padrão Chessnut permanecem. O pacote Medieval HD é distribuído separadamente; não incluído no ZIP da versão.

### v1.3.4 — Medieval HD e atalho do Windows
O conjunto Medieval HD aprovado (12 imagens WebP RGBA de 256 × 256) está integrado em app.js e na galeria, sem importação ou conexão externa. Agora são 23 conjuntos integrados e 18 tabuleiros (414 combinações, além do slot personalizado). O Chessnut e as escolhas existentes permanecem inalterados; selecione Medieval HD independentemente do tabuleiro. O inicializador cria ou repara `CAISSA.lnk` na Área de Trabalho do usuário, com o ícone próprio, usando a localização do Windows (inclusive redirecionada). Não exige administrador, não cria múltiplas cópias e preserva atalhos não gerenciados. Se houver bloqueio de política ou permissão, o aplicativo ainda abre e registra o erro em data/launcher.log. A instalação deve permanecer em uma pasta fixa. O processo desktop novo também prepara o atalho, inclusive no primeiro lançamento após atualização. Os testes de Windows usam uma pasta temporária.

## CAISSA 1.3.8 — treinamento compacto
O painel lateral de treinamento possui duas abas exclusivas: Sessão e Configurar treino. Ao iniciar uma sessão com sucesso, o CAISSA retorna automaticamente à aba Sessão. Em telas de desktop o painel tem altura limitada e rolagem interna; os filtros e os comandos de análise continuam disponíveis. O Stockfish 19 oficial é instalado automaticamente no Windows quando ausente, com SHA-256 e teste UCI, em `%LOCALAPPDATA%/CAISSA/engine`. Instalações antigas do motor continuam reconhecidas; se o download falhar, o botão de nova tentativa permanece disponível. A primeira instalação requer internet; o motor não é incluído no ZIP de atualização e funciona offline depois de instalado.

## CAISSA 1.3.10 — interface organizada
Configurações e Progresso passam a usar abas independentes, com prévia de aparência ao lado da galeria, sem rolagem interna nas galerias. A rolagem continua disponível por mouse, toque e teclado sem trilhos visíveis. O treinamento mantém um painel de sessão compacto; os filtros não têm uma segunda área de rolagem. A versão exibida continua derivada de version.json.

## CAISSA 1.3.11 — treinamento fixo
Em janelas de desktop (largura a partir de 621 px e altura a partir de 480 px), a área de treino não rola como página. Cabeçalhos e controles usam menos espaço vertical; a regra de tamanho do tabuleiro e das imagens das peças permanece inalterada. Os controles principais ficam fixos e os filtros e detalhes de análise podem ser navegados internamente sem barras visíveis. Em janelas muito pequenas, mantém-se a rolagem para não cortar o tabuleiro. Testes de navegador verificam encaixe e tamanho em diferentes resoluções.

## CAISSA 1.3.12 — reinício automático
Ao baixar uma atualização ou selecionar um ZIP confiável, o app verifica o salvamento do perfil e solicita reinício ao inicializador Windows. Se houver treino ativo, análise livre ou conflito de perfil, a instalação fica preparada para nova tentativa. O launcher aguarda importações e instalação do motor, encerra seus próprios processos, aplica o pacote com backup e abre um novo launcher. A primeira migração a partir de um launcher antigo ainda exige fechar e abrir manualmente; caso o processo antigo continue em memória após a instalação, feche e abra mais uma vez para ativar o suporte. O modo servidor sem launcher continua com instalação manual. O histórico salvo, preferências e banco não são substituídos.

## CAISSA 1.3.13 — identidade e Stockfish
Ícone nativo multirresolução redesenhado e suavizado; identidade Windows mantida e atalhos atualizados. Stockfish passa por verificação UCI/isready real e exibe nome e caminho do motor. Na análise livre, profundidades 12/18/22 e análise automática opcional; variantes na perspectiva das brancas. Limites de tempo continuam aplicados, de modo que a profundidade máxima não é garantida. Não há análise automática durante problemas avaliados. A instalação oficial permanece automática no Windows.

## CAISSA 1.3.14 — treino contra Stockfish
Seis níveis usam o parâmetro UCI Skill Level (0, 4, 8, 12, 16, 20); não equivalem a Elo humano. O adversário usa limites de profundidade e tempo. A barra opcional é recalculada com Skill Level 20, profundidade máxima 12, no início e após a resposta do adversário; não mostra setas durante a partida. Os exercícios avaliados continuam sem avaliação ao vivo. O tabuleiro preserva a largura original no desktop com a barra no espaço lateral; telas estreitas usam o encaixe anterior.

## CAISSA 1.3.15 — revisão local de partidas
Nova área Análise: importação PGN padrão (linha principal, até 400 meios-lances), FEN, revisão de linha do treino, profundidade selecionável, gráfico de avaliação, navegação, contagem por lado, símbolos e alternativas. O CAISSA usa uma aproximação logística de resultado esperado e faixas públicas de classificação; precisão, regras de lance brilhante/ótimo e oportunidade perdida são estimativas próprias. Livro usa apenas um pequeno repertório inicial explícito, não um banco completo. Não há equivalência garantida com Chess.com nem uso de seus ativos gráficos. Análise local sequencial, cancelável entre buscas. Correção da sincronização do teste de treino do motor e símbolo de mate no treino tático.

## CAISSA 1.3.16 — importação Chess.com
Na área Análise, informe seu usuário público Chess.com, selecione o mês e filtre por ritmo/resultado. A API oficial de leitura fornece somente partidas públicas concluídas de xadrez padrão. Cada partida pode ser carregada na revisão local. O usuário é lembrado neste dispositivo; arquivos mensais são mantidos em cache temporário em memória (até oito), e requisições são serializadas. Sem senha, token, scraping ou acesso a partidas ao vivo. Se a API estiver indisponível, importe PGN manualmente. CAISSA não é afiliado ao Chess.com. A revisão e os ícones são implementações independentes do CAISSA.

## CAISSA 1.3.17 — histórico de rating interativo
Eixos com rating e datas, seleção por ponteiro ou controle de histórico, filtros por 7/30 dias, últimos 60 ou histórico completo. Mostra data/hora, rating, variação, resultado e dificuldade registrados (sem inventar dados antigos ausentes). O eixo horizontal representa a ordem dos exercícios. Amostragem visual apenas acima de 1500 registros; todos continuam selecionáveis. Atalho de Análise na página inicial. Corrige supressão de clique após arrastar peças.

## CAISSA 1.3.18 — uma janela na barra de tarefas
O supervisor usa uma janela auxiliar durante a inicialização e é retirado da área de trabalho (withdraw, não iconify) ao abrir a academia. Continua coordenando o servidor, atualizações e encerramento, sem aparecer como segunda miniatura. Em falha, escolha de navegador ou instalação ainda ativa após fechar a academia, a janela de recuperação é exibida. Mantém os dados e o reinício automático. Teste unitário valida a política de visibilidade; comportamento do shell Windows precisa ser validado em uso real.

## CAISSA 1.3.19 — revisão com qualidade preservada
A revisão reutiliza um processo Stockfish e a tabela de transposição por blocos de até quatro posições (dois na profundidade 22). Três variantes em todas as posições, força máxima, profundidade solicitada sem movetime; watchdog de 180 s por posição interrompe a busca em caso de excesso em vez de simular profundidade. Até oito threads (limitadas a metade dos processadores lógicos) e 256 MB de hash. Gráfico branco acima do equilíbrio e preto abaixo. Explicações locais de lances baseadas em perda estimada, mate, captura, roque, xeque e variantes reais; não são o treinador proprietário do Chess.com. Análise livre e adversário mantêm limites de tempo anteriores. A velocidade depende do hardware e da posição, e a revisão máxima pode levar mais tempo que antes por não truncar buscas.

## CAISSA 1.3.20 — revisão visual e didática
Gráfico branco/preto preenchido em toda a altura, pontos críticos e detalhes ao passar o mouse. Setas da posição atual (melhor ou três opções), retorno à posição anterior e exploração de variantes legais sem alterar a partida. Resumo e explicações com motivos geométricos verificáveis (ataque duplo/cravada), capturas e PV. Usa WDL do Stockfish quando disponível, com fallback logístico; comparação da jogada com alternativa da mesma profundidade na raiz quando disponível. Precisão independente: média aritmética/harmônica ponderada, excluindo lances forçados; não é CAPS2 nem foi calibrada empiricamente contra Chess.com. Cache em memória de até 512 avaliações completas por FEN/configuração/versão durante a sessão. Threads e Hash configuráveis; preserva três variantes e busca em profundidade total, sem prometer redução de tempo. Repetições de posição não carregam histórico completo de repetição UCI; classificação especial e motivos são heurísticas.


## CAISSA 1.3.21 — variantes hipotéticas com análise automática
Na revisão, mova uma peça por clique ou arraste para iniciar uma linha independente. O Stockfish avalia a posição anterior e a nova na profundidade escolhida ao criar a variante, com três linhas e o mesmo cache da revisão. A classificação local, barra, setas e explicação são atualizadas quando a busca termina; buscas obsoletas não substituem a posição atual. Use os botões da variante para navegar ou voltar à partida original, cuja precisão, gráfico e lista de lances permanecem separados. Promoções têm escolha de peça; lances ilegais são rejeitados. A classificação hipotética não atribui Livro ou Brilhante automaticamente e não replica o algoritmo proprietário do Chess.com. Não há redução automática da profundidade; o tempo varia com a posição e o computador.


## CAISSA 1.4.0 — Academia integrada
- Nova seção Academia: plano ajustável de 30/60/120/180 minutos, diagnóstico por temas com tamanho de amostra, sessão adaptativa por ponto fraco, conjunto Woodpecker fixo e repetição sem Elo adicional, treino de cálculo SAN/UCI sem mover peças, ocultação parcial/total de peças, reconhecimento de temas táticos e oito conceitos posicionais guiados.
- Exercícios pessoais: na revisão concluída, salve erros das brancas, pretas ou ambos. A seleção usa perda esperada e exclui alternativas quase equivalentes quando disponíveis. A resposta é a referência do motor, não uma prova de unicidade. Não altera o Elo tático. Repertório de aberturas com linhas legais PGN/SAN/UCI, memorização por cor e datas de revisão espaçada. Biblioteca local de até 300 partidas, explorador de prefixos e resultados conhecidos. Consulta opcional Lichess Masters envia apenas FEN e exige conexão; sem copiar base integral.
- Finais, defesa, conversão e editor FEN: seis posições fundamentais para jogar contra Stockfish; edição por peça, validação básica de posição e análise. Partidas de treino cronometradas com incremento, cores e níveis do motor; não equivalem a torneios FIDE e não cobrem todas as regras de adjudicação. Consulta Syzygy online opcional via Lichess ou local em pasta syzygy da biblioteca (requer python-chess e arquivos .rtbw/.rtbz instalados pelo usuário); até sete peças, sem direitos de roque, com WDL/DTZ, nunca avaliação inventada quando indisponível. A consulta local não está empacotada com as bases.
- Revisão: variantes salvas por posição raiz, preservação automática de uma continuação ao divergir, navegação entre linhas; mapa geométrico de controle e peças atacadas, não prova de captura legal. Gráfico/precisão da partida original preservados. Cache SQLite de até 4096 buscas completas, separado do perfil e invalidado por identidade do binário, versão, profundidade e parâmetros. Backups JSON diários (até 14) na biblioteca e exportação por data; recuperação manual para evitar sobrescrever dados incorretamente.
- Preferências de animação e atalhos Alt+1–4 (ativar/desativar), tela cheia quando suportada, histórico de versões e diagnóstico exportável. Dados de estudo ficam nas preferências do perfil local; cópias e atualizações preservam os registros. A análise em blocos mantém a profundidade selecionada, sem corte de qualidade. O processo Stockfish ainda é recriado por bloco, e o cancelamento imediato de busca obsoleta ainda não foi implementado; não há árvore PGN completa com comentários/NAG, avaliação pedagógica geral de estratégia nem equivalência a Chess.com. Integrações externas testadas com respostas simuladas; disponibilidade depende do serviço e dos arquivos locais.


## CAISSA 1.5.0 — estudo aprofundado e motor persistente
- Stockfish: processo UCI reutilizado entre buscas, opções reaplicadas quando mudam, busca de revisão mantém profundidade e MultiPV. Identificadores de requisição permitem interromper buscas obsoletas de variantes e cancelar revisões/lotes; uma busca cancelada encerra o processo e o próximo pedido cria outro, impedindo mistura de respostas. Análise livre e adversário ainda têm os limites de tempo existentes. Cache de resultados completos permanece em disco.
- Árvore de estudo PGN: importação de RAV aninhadas, comentários e NAG, navegação, incorporação de variantes, anotação e exportação PGN; último estudo serializado no perfil. A revisão original continua usando a linha principal. A árvore tem limites de entrada e não substitui um editor PGN multi-arquivo.
- Análise em lote: selecione 5, 10 ou 20 partidas públicas concluídas do mês e filtros atuais do Chess.com. A fila é sequencial para não concorrer pelo motor; preserva profundidade, extrai erros do usuário e salva partidas completas, permite cancelamento. Não avalia partidas ao vivo. Exercícios pessoais passam a ter revisão espaçada, priorizados por vencimento e gravidade.
- Explicações posicionais: mudanças verificáveis no número de peões isolados, dobrados, passados, peças menores fora da fileira inicial, torres em colunas abertas e escudo de peões. São descrições geométricas, não uma prova de plano estratégico ótimo. Diagnóstico adaptativo considera erros recentes ponderados pela dificuldade e amostra mínima. Woodpecker mostra histórico dos ciclos. Cinco posições adicionais de finais de estudo.
- Torneio de treino contra Stockfish com 3/5/7/9 rodadas, cores alternadas, ritmo e nível fixos, pontuação e registro local. Não simula emparceiramento suíço nem adjudicação FIDE integral. Sons clássico/suave/retrô com volume selecionável, quatro atalhos Alt personalizáveis e verificação de duplicatas. Recuperação de perfil: ao encontrar payload inválido, tenta a revisão anterior e os backups JSON por data, sem substituir automaticamente o original. Corrupção física do banco ainda pode exigir restauração manual. Integrações Lichess e tabelas Syzygy dependem da disponibilidade externa e dos arquivos instalados; testes de adaptadores usam dados simulados.


## CAISSA 1.6.0 — Laboratório e estabilidade
- Academia > Laboratório: nove aulas introdutórias organizadas por nível; treinador de 1–3 lances candidatos com Stockfish, profundidade selecionada, expectativa de resultado e motivos verificáveis; treino de coordenadas cronometrado em ambas as perspectivas; adivinhar lances de uma partida-modelo (Ópera, 1858) ou de qualquer PGN próprio; treino às cegas em notação contra o motor; importação de repertório PGN ramificado por folha com revisão espaçada.
- Biblioteca independente em SQLite: coleções PGN de até 10.000 partidas/40 MiB por importação, validação de lances no cliente, pastas, busca por texto e jogador, paginação, deduplicação por pasta e reabertura na revisão. Limite de 400 meios-lances por partida conforme parser existente. O teste de banco usa 2.000 registros sintéticos; não mede todos os cenários de desempenho.
- Calendário de 35 dias e meta de duração, acertos e erros recentes por tema, intervalos de Wilson, tempo médio; métricas de atividade registradas não são rating competitivo. Comparação opcional do primeiro lance alternativo de cálculo ou erro pessoal: não prova equivalência de toda a variante.
- Interface: atalhos iniciais ocultáveis, modo concentração, tamanho ajustável do painel de revisão, setas e círculos manuais com botão direito, estilo experimental de resposta do motor (agressivo/posicional/defensivo) escolhendo entre alternativas próximas; motor padrão inalterado. As anotações gráficas ficam na sessão, não são exportadas ao PGN.
- Diagnóstico local de SQLite, espaço livre e motor, exportação de diagnóstico, recuperação explícita de perfil a partir de backup JSON para novo banco com quarentena do original. Retorno manual: fechar CAISSA, executar python launcher.py --rollback na pasta do aplicativo e confirmar RETORNAR. Requer cópia anterior completa; dados locais não são revertidos junto com o código.
- Token Lichess opcional, em memória apenas, enviado exclusivamente ao explorador oficial de mestres quando o usuário consulta. Não é salvo no perfil; não é necessário para o modo offline. Disponibilidade do serviço e permissões dependem do Lichess.
- Novas rotinas pedagógicas puras em training.js e módulo de interface isolado em app.js, mantendo a compatibilidade com o atualizador anterior. A modularização completa em arquivos, cursos extensos e biblioteca comentada ampla, validação externa ao vivo, busca unificada em todos os tipos de estudo, benchmark completo de memória/CPU e auditoria de segurança independente permanecem trabalhos futuros.


## CAISSA 1.7.0 — Formação e pesquisa integrada
- Trilha ampliada de 9 para 33 aulas curtas de fundamentos, tática, estratégia, finais, cálculo e avaliação. Filtros por nível e aulas pendentes; progresso persistente. Conteúdo introdutório e intermediário, não curso completo para títulos FIDE.
- Quatro partidas-modelo com comentários autorais: Ópera (1858), Imortal (1851), Sempre-Viva (1852) e Réti–Tartakower (1910). A linha tradicional de cada partida é reproduzida pelo motor de regras e pode ser estudada por lances ou aberta na revisão. As notas históricas distinguem a linha tradicional de uma reconstrução documental e não prometem que todos os lances foram os melhores.
- Busca global com normalização de acentos para cursos, partidas-modelo, repertório, erros pessoais, partidas locais, estudos PGN, exercícios já estudados/favoritos e Woodpecker, além de consultas à biblioteca SQLite. Resultados limitados e paginados; não pesquisa toda a base Lichess de milhões de exercícios por texto.
- Setas e círculos manuais salvos no perfil por FEN (até 300 posições, 32 marcas por posição); ainda não exportados como comentários gráficos PGN.
- Laboratório isolado do app.js em training.js, mantendo os arquivos existentes para compatibilidade com o atualizador das versões anteriores. Modelo de dados, regras e conteúdo permanecem separados da interface dentro do módulo. Não é reescrita total.
- Segurança local: proteção adicional contra requisições cross-site, tipos de conteúdo obrigatórios nas rotas de análise e importação de atualização, rejeição de Transfer-Encoding inesperado, política de recursos de mesma origem e mensagens explícitas para erros externos 401/403/429. Testes de regressão HTTP. Não equivale a auditoria externa independente.
- Stockfish: encerramento com join da thread de leitura, contadores observáveis de processo/thread/fila/Hash e teste de 40 buscas reais com PID reutilizado, uma única thread leitora, limpeza ao fechar e limite para crescimento de alocações Python. Não mede RSS total do Stockfish nem substitui benchmark de longa duração.
- Workflow separado de consulta real a serviços públicos Lichess Masters/Syzygy, sem tokens. A disponibilidade de terceiros não condiciona o funcionamento offline. O uso autenticado requer token do próprio jogador e não é verificado sem uma credencial autorizada.


## CAISSA 1.8.0 — Syzygy local e análise ao vivo
- Configurações > Biblioteca > Syzygy offline: escolha conjuntos de 3, 4 ou 5 peças (10, 70 ou 290 arquivos WDL/DTZ). Instalação em segundo plano pelo próprio aplicativo, com progresso, pausa, reaproveitamento dos arquivos já verificados, SHA-256 do manifesto do espelho Lichess, substituição atômica e espaço livre mínimo. O conjunto de 5 peças ocupa aproximadamente 939 MiB; não é incluído no ZIP para evitar downloads repetidos. A pasta permanente conserva as tabelas nas atualizações. O leitor python-chess 1.11.2 é obtido do PyPI com SHA-256 fixado e código-fonte/licença preservados, sem executar scripts de instalação nem modificar o Python do sistema. Conjuntos maiores podem ser copiados manualmente à pasta, com arquivos obtidos de fonte confiável e verificados.
- Stockfish recebe SyzygyPath e SyzygyProbeLimit automaticamente; a configuração é reaplicada após instalação e o cache de revisão considera a identidade das tabelas. O número de acessos às tabelas é exibido quando disponível. A consulta explícita offline continua disponível em Academia > Finais e editor.
- Análise livre: resultados progressivos do motor, linhas clicáveis, barra e seta atualizadas, profundidade, nós, nós/s e acessos Syzygy. Marque Analisar automaticamente para recomeçar na nova posição, ou Análise contínua para buscar sem limite de profundidade até parar/trocar posição (limite de segurança de 10 min por busca). A busca por profundidade permite até 40, sem corte deliberado por tempo dentro do limite de segurança de 180 s. Treino contra motor mantém sua lógica própria. A navegação e o botão Parar não esperam a avaliação final.
- Revisão: controle opt-in Stockfish ao vivo na posição selecionada; atualizações provisórias separadas das métricas de classificação e precisão da partida. O cálculo definitivo continua com a profundidade selecionada. A busca anterior é cancelada ao trocar a posição, mudar configurações, sair da página ou fechar a janela quando o navegador permite. Cancelamento normal envia stop ao UCI, drena bestmove e reutiliza o processo; falhas recriam o processo. Sem concorrência de dois motores nem redução automática de qualidade.
- Validação: workflow de integração baixa e valida os dez arquivos reais de 3 peças, confirma os 70/290 registros dos manifestos maiores, instala leitor e consulta local sem recorrer ao serviço online; verifica acessos reais do Stockfish. O download completo de 5 peças e a instalação no computador do usuário não são executados pelo CI. Teste real de progresso/cancelamento e regressão de interface. A análise ao vivo não é reprodução do algoritmo proprietário do Chess.com.


## CAISSA 1.9.0 — clareza e experiência de uso
- Navegação da Academia e das ferramentas com títulos e descrições em português, orientações antes de cada atividade e textos mais diretos em treino, análise, progresso e configurações.
- Dados e backups, endereço de atualizações, instalação manual e detalhes da metodologia de precisão agrupados em seções expansíveis. Recursos existentes e dados preservados.
- Ajustes responsivos para telas menores, alvos de toque maiores, melhor hierarquia de texto e espaçamento; testes de navegação e largura em 390, 800 e 1200 pixels. Não transforma o Caissa em aplicativo Android: o servidor local continua necessário.

### 1.10.0 — encaixe de tela
Navegação e conteúdo em regiões distintas do aplicativo, rolagem restrita à área principal (sem conteúdo passando por trás do menu), reinício da rolagem ao trocar de página, painel inicial compacto, áreas de toque consistentes e treino adaptado à orientação. Android reserva espaço para as barras do sistema, incluindo a barra de tarefas do tablet. Testes de regressão verificam os limites de cada região durante a rolagem e em diferentes dimensões. 

### 1.11.0 — Treinador de revisão
Explicações contextuais acima do tabuleiro para lances da partida e variantes hipotéticas, com classificação, avaliação, resposta e melhor alternativa exploráveis. Detalhes verificam lances legais, material, motivos táticos e estrutura; quando o motivo não é demonstrado, o treinador informa a limitação.


## Caissa Database — biblioteca oficial e estudos
- Os arquivos mensais oficiais do Lichess Broadcast são oferecidos sob CC BY-SA 4.0, não CC0. Fonte: https://database.lichess.org/#broadcasts ; licença: https://creativecommons.org/licenses/by-sa/4.0/ . O CAISSA importa a linha principal, remove comentários e ramificações e conserva metadados de partida; o acervo derivado mantém essa licença. Notas privadas criadas pelo usuário ficam separadas em `data/games.sqlite` e não são publicadas.
- Ative a sincronização na seção Database. O processo local verifica o manifesto diariamente enquanto o servidor está aberto, baixa arquivos novos/alterados e verifica SHA-256. A primeira importação exige espaço em disco; pause pelo painel. Partidas corrigidas pela fonte podem aparecer como novas entradas se os lances ou metadados identificadores mudarem; a deduplicação exata não resolve todas as equivalências entre fontes.
- Importe PGNs históricos de até 8 MiB por arquivo, obtidos legalmente pelo usuário. A cobertura histórica depende dos arquivos importados; ainda não há distribuição de uma base pré-2020 pelo CAISSA. PGN Mentor oferece coleções de Mundiais e Candidatos, mas a licença de redistribuição não foi confirmada.
- A busca de posição exata usa FEN (sem contadores de lances), percorre lotes de 200 partidas e encontra transposições; ainda não é um índice de milhões de posições. Filtre pelo torneio ou jogador para reduzir custo.
- O painel ao vivo lista campeonatos oficiais pelo Lichess e atualiza uma rodada escolhida a cada 30 s enquanto o Database estiver visível. A análise trabalha em uma cópia para não sobrescrever variantes; retorne à lista para atualizar. As partidas finalizadas entram no acervo quando publicadas nos arquivos mensais, não imediatamente.
- A análise tenta Syzygy local automaticamente quando há até sete peças e nenhum direito de roque. A consulta online é opcional. O Stockfish permanece disponível se não houver tabela.
- O botão Criar exercício desta posição usa MultiPV na profundidade 18 e exige uma diferença de expectativa de pontuação mínima de 0,12 entre os dois melhores lances à mesma profundidade; a solução é estimada pelo motor, não demonstrada. O exercício é guardado na fila pessoal da Academia, não no catálogo global.
- O servidor HTTP atual é restrito a loopback por design. Não o exponha à internet. Banco central, contas, autenticação, autorização, sincronização incremental de notas com revisões e tratamento de conflitos, hospedagem e APK exigem arquitetura e validação separadas. Não existe serviço central implantado nesta versão.


### Acervo anterior a 2020
Na seção Database, clique em **Baixar e importar acervo histórico**. A fonte é *Chess Database*, Schaigorodsky, Perotti e Billoni (2016), DOI https://doi.org/10.6084/m9.figshare.4276523.v1, CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Contém aproximadamente 3,5 milhões de registros brutos de 1783–2009. Nem todos são partidas oficiais verificadas. O importador consulta a versão 1 do depósito, verifica a licença, o tamanho e o MD5 fornecidos pelo Figshare, lê o PGN compactado sem extraí-lo para o disco e valida a linha principal. Elimina comentários e variantes da fonte, preserva a atribuição no PGN e não inclui datas desconhecidas ou posteriores a 2019. Reserve pelo menos 10 GiB livres. A quantidade realmente importada é mostrada no aplicativo. Pausar mantém os lotes já inseridos; uma nova tentativa reaproveita o ZIP completo verificado, se disponível, e ignora duplicatas exatas (a leitura pode recomeçar). Não é distribuído o arquivo bruto no pacote do aplicativo.

Para 2010–2019, acesse https://lumbrasgigabase.com/en/download-area-en/?lgbdl_3_314=2 e obtenha os PGNs OTB 2010–2014 e 2015–2019. O provedor exige aceitação de sua licença CC BY-NC 4.0 (https://creativecommons.org/licenses/by-nc/4.0/), por isso não se automatiza esse download nem se incorpora ao acervo comercial. Após aceitar e extrair os arquivos .7z, feche o Caissa e execute, na pasta da instalação, `python server.py --import-historic "C:\\caminho\\partidas.pgn" --lumbra-noncommercial`. O modo atribui Lumbra's Gigabase © Michael Jansen e separa a coleção não comercial. Para outros PGNs locais legalmente obtidos, use `--import-historic` sem essa opção. Também são aceitos ZIPs com PGNs; não são aceitos .7z diretamente. O acervo completo ainda precisa ser baixado e validado em uma instalação real. Não há garantia de cobertura integral dos Mundiais/Candidatos.

### Lumbra no painel Database
Acesse **Lumbra’s Gigabase · partidas presenciais**, abra os downloads oficiais e aceite os termos no site da fonte. Para o snapshot de 01/12/2026, os arquivos OTB 2010–2014 e 2015–2019 ocupam respectivamente 434,94 MB e 453,57 MB compactados. Extraia o .7z com 7-Zip, selecione o PGN ou ZIP (até 8 GiB) no painel, confirme a licença CC BY-NC 4.0 e clique em Importar Lumbra. A transferência local é feita em blocos de 4 MiB, seguida de importação em fluxo, com pausa e contagem de partidas. O arquivo de preparação é removido após conclusão ou cancelamento. A coleção fica separada das bases de uso comercial, com atribuição a Michael Jansen e deduplicação exata dentro da coleção; cópias de fontes com licenças independentes podem coexistir. Não há download automático do site de terceiros, nem redistribuição do acervo no pacote. A licença não comercial exige autorização adicional para uso comercial; não disponibilize esta coleção em serviço comercial. O comando de terminal continua como alternativa. Não há suporte a .7z diretamente nesta implementação.

### Coleta pessoal de partidas recentes (Windows)
O coletor local está ativado por padrão quando o servidor é iniciado normalmente. Consulta até 100 transmissões oficiais recentes do Lichess, registra rodadas em SQLite e processa até 30 rodadas pendentes por ciclo, com consultas sequenciais e pausa entre elas. Cada ciclo aguarda aproximadamente um minuto antes da próxima consulta. Importa somente partidas com resultado definitivo, valida os lances, preserva atribuição e ignora duplicatas exatas. A fila sobrevive a reinícios; rodadas ausentes na listagem recente poderão ser recuperadas pelo acervo mensal, que deve ser ativado separadamente. Não há garantia de latência de 1–5 minutos para todos os torneios: depende da cobertura do Lichess, da quantidade de rodadas, da conexão e dos limites da API. Caso a API exija autenticação, configure um token Lichess de escopo study:read no painel Database (ou variável CAISSA_LICHESS_TOKEN). O token configurado no painel fica no banco local em texto simples e não é devolvido pela API de status; não compartilhe o arquivo games.sqlite. No Windows, marque Iniciar Caissa ao entrar no Windows para criar o atalho no Startup do usuário. Fechar a janela de estudo mantém o inicializador ativo enquanto a coleta estiver habilitada; Encerrar, desligar ou suspender o PC interrompe a coleta. Não há serviço em nuvem nem processo ativo com o PC desligado. Não exponha o servidor loopback à internet.

### Pesquisa avançada e estudos (Caissa Database)
- O índice de metadados é incremental; os filtros por ano, ECO, rating mínimo de ambos os jogadores e nome normalizado/cor dependem dos registros já indexados. Valores desconhecidos de ECO ou Elo não são inventados. O perfil de jogador usa o nome nos PGNs e pode não unificar aliases; as médias anuais de rating são amostras das partidas, não a lista histórica oficial da FIDE.
- Ative opcionalmente **Indexar todas as posições** para buscar posições exatas e transposições por hash de 128 bits e explorar as continuações do acervo, inclusive por jogador/cor. O índice completo pode ocupar dezenas de GB ou mais e demorar em acervos de milhões de partidas; a tarefa incremental para quando restam menos de 2 GiB. A busca por peões, material ou disposição das peças usa lotes de 200 partidas. A opção de índice parcial retorna somente jogos já indexados; desmarque para pesquisar todas as fontes por lotes.
- Coleções pessoais preservam os originais. Possíveis duplicatas entre fontes são identificadas por nomes normalizados, ano, resultado, posição inicial e linha principal; não são removidas automaticamente, para evitar perder partidas distintas ou anotações e misturar licenças.
- O acompanhamento de repertório mostra partidas indexadas do mês corrente que atingem a posição marcada; não afirma que cada lance seja uma novidade teórica. O treinador oferece partidas da mesma posição de um erro da Academia quando houver correspondência no índice. O explorador local permite preparação por adversário e cor. Não há garantia de correspondência para todos os erros.
- Ao seguir uma partida de uma rodada, o tabuleiro é atualizado a cada 30 s se a nova linha estender a original e não houver uma variante/revisão em andamento. Se a transmissão corrigir lances anteriores, volte à rodada e reabra a partida. Não substitui a transmissão oficial.
- A análise completa pode ser guardada por partida, com identidade do binário e das tabelas Syzygy. Ao recuperar uma análise incompatível com o motor atual, o painel informa que se trata de análise histórica. O cache separado de posições mantém até 100 mil entradas; análises salvas explicitamente não dependem desse limite.
- Backup diário de estudos, coleções, posições acompanhadas e análises em JSON (14 snapshots recentes) em `data/database-backups` ou na biblioteca permanente Windows. Backup integral SQLite é opcional e consome espaço semelhante ao banco. Para recuperação integral, encerre o Caissa, preserve o games.sqlite atual e restaure uma cópia do arquivo de backup na biblioteca. O backup integral contém as configurações locais, inclusive o token Lichess se configurado; não compartilhe. Use Recuperar backup de estudos para restaurar os registros ausentes de um snapshot local de até 128 MiB, incluindo partidas originais, notas, coleções, análises e repertório. Os dados atuais têm prioridade e não são sobrescritos.
- A cobertura histórica dos Mundiais e Candidatos, o desempenho com milhões de jogos e a latência real de ingestão precisam ser medidos em uma instalação com os acervos efetivamente baixados.

### Melhorias de confiabilidade da biblioteca local
O banco de partidas usa SQLite WAL e transações de até 100 registros, com interpretação PGN fora das transações de escrita. A importação verifica espaço livre e preserva os lotes confirmados. O backup diário de estudos é renovado a cada hora e pode ser recuperado pela interface sem substituir estudos existentes. O backup integral continua opcional. A proteção local não substitui uma cópia em outro disco. A indexação e as importações reais de milhões de registros precisam ser aferidas no equipamento de destino.

### CAISSA 1.21 — Identidade, repertório e diagnóstico
- Índice incremental dos IDs FIDE declarados nos PGNs (WhiteFideId/BlackFideId), com busca por nome ou ID, agrupamento de aliases somente pelo mesmo ID e separação dos homônimos com IDs distintos. Não consulta nem certifica o cadastro FIDE; registros sem ID continuam agrupados por nome e podem conter homônimos. O perfil agregado por ID permanece pendente.
- Importação/exportação PGN do repertório (linha principal, até 100 linhas, preservação da cor por CaissaSide, sem duplicar sequências iguais). Diagnóstico por tema nas últimas 500 tentativas, com mínimo de cinco e atalho para configurar o treinamento.
- Correção da fila de metadados para registros recuperados abaixo do maior ID, cobertura por ano mesmo antes da indexação e navegação da árvore de estudos a partir de qualquer posição da partida.

### CAISSA 1.22 — Continuidade do estudo
- Perfil e explorador respeitam a seleção por ID FIDE ou nome exato. O índice de identidade avança pelo maior ID e recupera lacunas. A revisão retoma os resultados parciais da mesma partida e configuração durante a sessão da página; não persiste análises parciais após reiniciar. Análises completas de partidas da biblioteca são salvas automaticamente por padrão, preservando uma avaliação compatível mais profunda. Indicador heurístico da fase da partida e quatro posições adicionais de finais para praticar.

### CAISSA 1.23 — Continuidade, repertório e estudo diário
- Checkpoints SQLite de análises da biblioteca, vinculados ao digest da partida, profundidade e identidade do motor/tabelas. Retomada pelo botão de revisão na mesma profundidade após reabrir. Checkpoints não são incluídos no backup JSON reduzido; o backup SQLite integral os conserva. A análise completa segue separada.
- Filtro de partidas analisadas/anotadas e exportação PGN original de partidas selecionadas na página atual. Não remove atribuições nem modifica partidas.
- Diagnóstico posicional determinístico (material, peões isolados/dobrados, ocupação do centro, peões à frente do rei e bispos), sem confundir indicadores com conclusões do motor. Árvore de continuações do repertório por FEN sem contadores, com transposições quando os demais campos coincidem. Agenda adaptativa simples, não FSRS. Checklist diário preenchido manualmente, não cronômetro automático.

### CAISSA 1.24 — Comparação, finais e escala
- Comparação visual entre o lance da partida e a primeira alternativa encontrada pelo motor, reinício explícito da revisão, inspeção individual de possíveis duplicatas sem exclusão e preservação de seleção PGN durante atualizações automáticas.
- Seis lições de finais guiados e marcação manual de domínio. Lucena e Philidor são exercícios inspirados, não posições históricas certificadas. Validação de legalidade, não prova de resultado.
- Benchmark sintético de pesquisa: no checkout do código, execute `python scripts/benchmark_database.py --rows 1000000`. O preflight usa 10 mil registros. Não usa dados pessoais nem mede a indexação de posições ou o desempenho real do computador do usuário.


### CAISSA 1.25 — painel de treino e clareza visual
- Painel inicial com tentativas avaliadas, precisão sem ajuda em sete dias e comparação com a semana anterior (mínimo de cinco tentativas por semana para a variação). Recomendações usam os temas das últimas 500 tentativas válidas, sem equivalência com Elo FIDE.
- Estado do repertório por cor, com linhas vencidas e sem sequência de acertos; não mede cobertura teórica externa. Diagnóstico posicional complementado por colunas abertas e peões passados.
- Perfis de recursos do Stockfish (econômico, equilibrado, desempenho), com limite de threads do dispositivo, sem alterar profundidade ou MultiPV. Não são benchmarks de velocidade; 1 GB de hash é uma opção explícita.
- Painel inicial e navegação responsiva reorganizados, foco de teclado visível e controles compactos. Nenhuma migração de banco ou de perfil.
- Testes unitários e de interface adicionados; benchmark real com acervo integral, motor nativo Android e sincronização entre dispositivos continuam pendentes.


### CAISSA 1.26 — memorização, ritmo e progresso
- Repertório: equações de memória FSRS-4.5, parâmetros públicos fixos, alvo de retenção 90%, feedback binário Again/Good da linha completa e passo de reaprendizado de 10 minutos. Linhas antigas preservam o vencimento até a próxima revisão; parâmetros não são otimizados individualmente. Fonte: https://open-spaced-repetition.github.io/ts-fsrs/guide/model/fsrs-4dot5 .
- Finais: fila separada com autoavaliação Again/Hard/Good/Easy e persistência no perfil. Não valida a vitória automaticamente.
- Coach: meta diária e percentual a partir do checklist manual; não mede tempo ativo. Diagnóstico geométrico adicional de ameaças, centro e casas adjacentes ao rei.
- Biblioteca: índice incremental separado e não destrutivo de ritmo estimado pelo campo PGN TimeControl (base + 60 incrementos), bullet <3 min, blitz até 10 min, rápido <60 min, clássico a partir de 60 min. Controles compostos/ausentes permanecem desconhecidos; durante a indexação, filtros podem omitir partidas. Link para perfil FIDE oficial quando o PGN declara ID; não importa o cadastro nem confirma a identidade.
- Permanecem pendentes: cobertura histórica certificada, teste de acervo integral, múltiplos motores, integração Android nativa, instalador EXE e otimização individual do FSRS.


### CAISSA 1.27 — ferramentas de estudo
- Cronômetro iniciado manualmente, conta tempo enquanto a janela está visível, pausa ao ocultar e descarta saltos superiores a 15 segundos. Salva a cada 30 segundos e ao pausar; encerramento abrupto pode perder o intervalo ainda não gravado. Não soma ao checklist.
- Auditoria por posição e cor comparando o repertório com até 30 continuações observadas no índice local. Não avalia qualidade nem prova novidade teórica; depende de indexação.
- Finais: teste de um lance com WDL local Syzygy, considerando perspectiva do adversário e atualizando FSRS. Não comprova domínio de partida inteira nem otimalidade DTZ.
- Explicação adicional sobre variação da mobilidade legal estimada.
- Novo código isolado em src/study_tools.js, integrado ao training.js pelo script scripts/bundle_study_tools.py; código legado ainda precisa de modularização.


### CAISSA 1.28 — cadastro FIDE e benchmark do acervo
- Baixe a lista combinada XML oficial em https://ratings.fide.com/download_lists.phtml , extraia o XML e execute, com o Caissa fechado, `python server.py --import-fide-xml lista.xml --fide-month AAAA-MM`. Informe o mês real da publicação. As listas mensais ficam em banco separado com nome, título, federação e ratings quando disponíveis. O perfil é consultado pelo ID declarado no PGN; não há correspondência automática por nome, importação automática ou verificação de autenticidade do arquivo. Histórico depende das listas efetivamente importadas. A fonte não é redistribuída.
- No checkout do código, `python scripts/benchmark_real_library.py "caminho/games.sqlite" --player "Carlsen, Magnus"` mede consultas reais em modo somente leitura. Não grava no banco, não exporta nomes, e não mede análise do motor nem importação de PGN. O acervo do usuário não está disponível ao CI.


### CAISSA 1.29 — comparação experimental entre motores UCI
- Coloque um executável UCI de origem confiável manualmente na pasta do motor (Windows: %LOCALAPPDATA%/CAISSA/engine/secondary-uci.exe; Linux: engine/secondary-uci com permissão de execução). Alguns motores precisam de arquivos de rede neural próprios. O Caissa não baixa nem certifica executáveis de terceiros.
- Na revisão, abra Comparar dois motores UCI. Ambos pesquisam simultaneamente até 5 s ou a profundidade selecionada, com 1 thread e hash de até 128 MB quando suportado. O painel mostra profundidade atingida, linha e avaliação; escalas diferentes não são equivalentes. A busca principal não é modificada; o bloqueio impede outras pesquisas durante a comparação. Requer python-chess. Nenhum segundo motor foi instalado ou testado no computador do usuário.


### CAISSA 1.30 — candidato de instalador Windows
- O workflow Windows installer candidate empacota um CPython x64 privado, bibliotecas Tcl/Tk, python-chess, zstandard e pywebview em um instalador Inno Setup por usuário, sem alterar PATH ou exigir Python instalado. O instalador candidato é um artefato separado do ZIP oficial e só é carregado após teste de instalação e servidor local no runner. WebView2 pode continuar necessário para janela nativa. Não é assinado digitalmente. Não migra automaticamente instalações antigas em outras pastas; faça backup do perfil antes de migrar.
- O teste de dois processos UCI usa o Stockfish real nos dois papéis para validar integração e continuidade da análise normal. Compatibilidade com outros motores exige teste específico.


### CAISSA 1.31 — interface orientada por estado
- A página inicial deixa de exibir preparação de exercícios após a instalação. Stockfish e Syzygy exibem disponibilidade e recolhem manutenção quando prontos; a atualização da base continua acessível em detalhes.
- Biblioteca: fontes e manutenção ficam em seções recolhíveis com contadores e estados visíveis. Figshare concluído deixa de oferecer download; Lumbra continua importável para novas coleções sem inferir cobertura completa.
- Nenhum banco ou configuração de sincronização é alterado. Testes de navegador simulam componentes instalados, download e falha.


### CAISSA 1.32 — escolha de acervo e temas
- Figshare: tenta API v3 e v2 da versão 1, aceita formatos de licença CC BY 4.0 explícitos; quando ausente, consulta o registro oficial. Mantém validação de arquivo, tamanho e MD5. Download completo depende da fonte.
- Pesquisa agrupa possíveis duplicatas por assinatura indexada e data completa, dentro dos filtros ativos, priorizando anotações e análise. Desative em filtros avançados para ver todos os registros. Nenhuma exclusão automática; não garante ausência de duplicatas.
- Guia de acervo por etapas e link oficial. Categorias de exercícios filtram a lista sem selecionar todos os temas; cartões mostram descrições exclusivamente no Treinamento.


### CAISSA 1.32.1 — verificação de fontes reais
- A fonte mensal exibe o último arquivo importado e a data mais recente registrada localmente; isso não demonstra cobertura integral. O agrupamento de possíveis duplicatas é aplicado a pesquisas filtradas para evitar uma varredura global na abertura da biblioteca.
- Workflow Library live sources verifica metadados históricos, manifesto mensal, download e importação repetida de uma pequena coleção real (abril de 2020), e descoberta de rodadas recentes. Não baixa o acervo histórico completo, não testa importação Lumbra real e não confirma todas as partidas até hoje.


### CAISSA 1.32.2 — correção do retorno real do Figshare
- O teste público identificou que a versão 1 retorna licença com valor, nome e URL nulos. A página oficial declara CC BY 4.0. Quando a licença está ausente, aceita exclusivamente o DOI, versão, ID, tamanho e MD5 da edição conferida (arquivo 6971717, 870.891.090 bytes, MD5 90bed9e33640e7eab354a40dfd1eddb8). Licenças explicitamente divergentes continuam bloqueadas.
- Verificação de rede inclui leitura dos primeiros quatro bytes do ZIP para confirmar início do download; não transfere o arquivo integral. Reimportação de arquivo mensal real testada com 79 registros e zero novos na segunda importação; descoberta de rodadas recentes também passou no teste anterior.


### CAISSA 1.32.3 — acervo opcional e lista compacta
- O teste ao vivo identificou redirecionamento do Figshare para um domínio Cloudflare R2 específico, agora autorizado. Tamanho e checksum continuam obrigatórios; outros destinos R2 continuam bloqueados.
- O acervo original CC BY 4.0 pode ser disponibilizado como ZIP opcional em release de dados separado, após download integral e verificação MD5 e CRC. Não integra o instalador normal e não muda a versão mais recente do programa. O botão alternativo instala o ZIP verificado, e a instalação normal tenta esse pacote caso a fonte falhe. A disponibilidade depende do workflow de publicação do pacote.
- Lista de partidas mostra apenas jogadores, torneio, rodada e data. Rodada é extraída dos PGNs da página visível, sem reconstruir o banco nem inventar dados ausentes. Análises, ratings, resultados e filtros permanecem acessíveis em suas funções.


### CAISSA 1.33 — Lumbra completo
- Importação de todas as datas do acervo Lumbra CC BY-NC 4.0, inclusive após 2020. Escolha OTB Complete ou períodos no site oficial e aceite pessoalmente a licença. O Caissa não contorna a aceitação nem redistribui a coleção.
- Arquivo 7z aceito diretamente se o 7-Zip oficial estiver instalado (Windows ou PATH); PGNs são lidos em fluxo, sem extração integral. Limite de 8 GiB no arquivo enviado e 80 GiB descomprimidos para coleções Lumbra compactadas. O arquivo de origem do usuário não é removido.

### CAISSA 1.34 — downloads sob demanda
- Mesmo com sincronização mensal pausada, consulte o manifesto e importe meses selecionados ou todos os pendentes sem ativar o modo automático. A pausa da sincronização automática não cancela uma importação manual já iniciada.
- Nas transmissões, escolha uma partida finalizada para salvar offline; o servidor verifica a partida novamente. Não existe pesquisa remota global por jogador no acervo Lumbra/Figshare sem baixar os arquivos.

### CAISSA 1.35 — exportação da biblioteca para outro disco
- Em Database → Acervo e backups → Armazenamento e HD externo, informe uma pasta existente. A exportação usa SQLite Online Backup, verifica quick_check e cria uma pasta exclusiva com games.sqlite e manifesto. O original permanece ativo e intacto. Mantenha o disco conectado e o Caissa aberto até concluir; o backup inclui configurações privadas do banco. Não é uma migração do local ativo nem um backup de exercícios ou perfil.

### CAISSA 1.36 — filtros combináveis de partidas
- A tela Partidas permite buscar nomes de torneios locais, escolher um torneio e ano (até 50 sugestões), e combinar com jogador, fonte, resultado, Elo e ritmo. Ano exato, mês, rodada PGN e nome da abertura também estão disponíveis; ano/mês/rodada não dependem do índice de posições. O nome da abertura requer metadados indexados. A pesquisa é local e não implica cobertura integral das fontes.

### CAISSA 1.36.1 — reserva de espaço livre
- Configure a reserva em Acervo e backups → Armazenamento e HD externo. A configuração persiste entre reinícios e limita o avanço das importações mensais, históricas, Lumbra e indexação conforme o espaço livre. Os lotes confirmados permanecem. Não é cota rígida: espaço usado por outros programas, SQLite WAL e operações simultâneas podem variar; não afeta downloads do motor, exercícios ou Syzygy. Ajuste a reserva e reinicie a operação interrompida.

### CAISSA 1.36.2
- Corrige a ordem de montagem dos novos filtros no DOM e acrescenta regressão de pesquisa por ano na interface.

### CAISSA 1.37 — fila persistente de meses
- Em Acervo e backups → acervo oficial mensal → Baixar somente os meses que eu escolher, os meses manuais ficam em SQLite e são retomados pelo serviço local após reiniciar. Pause, retome ou cancele os pendentes; o arquivo mensal em curso pode terminar. A coleta automática possui controle independente. O arquivo interrompido é baixado novamente, não há retomada byte a byte. Partidas já importadas permanecem e o hash oficial evita importar cópias exatas.

### CAISSA 1.38 — localização ativa da biblioteca
- Database → Acervo e backups → Armazenamento e HD externo: indique uma pasta existente, clique em Usar outro disco na próxima abertura, encerre completamente o CAISSA e reabra pelo iniciador. O iniciador copia o SQLite enquanto o servidor está parado, verifica quick_check e troca o ponteiro apenas depois da cópia. Mantenha o disco conectado; se o banco externo faltar, o servidor não cria uma biblioteca vazia. O original é preservado (liberar espaço exige revisão manual após verificar a nova biblioteca). Exercícios, perfil, temporários e backups locais continuam na pasta original; a reserva de espaço considera ambos os discos. Não execute importadores CLI simultaneamente à transferência. Não use versões anteriores à 1.38 com um banco transferido: elas não conhecem o ponteiro e podem abrir uma cópia antiga.

### CAISSA 1.39 — retomada de arquivos mensais
- Downloads mensais do Lichess usam cache parcial identificado pelo SHA-256 do manifesto. Quando a fonte aceita HTTP Range, retomam do byte salvo; caso contrário reiniciam o arquivo. SHA-256 integral continua obrigatório antes da importação. Arquivos completos verificados são reaproveitados se a importação falhar; após sucesso são descartados. A interface informa bytes do arquivo atual. Esta versão não implementa retomada byte a byte para Figshare ou Lumbra.

### CAISSA 1.40 — preparação para grandes bibliotecas
- O indexador em segundo plano cria índices de torneio/data, data e fonte/data para acelerar consultas seletivas. A primeira construção pode ser demorada e ocupar espaço adicional. A paginação permite consultar além de 10 milhões de registros. O script de benchmark sintético aceita até 13 milhões de registros e um disco de teste (`python scripts/benchmark_database.py --rows 13000000 --directory CAMINHO`). Não mede a importação real de PGNs, indexação de posições ou uso do motor, e não comprova desempenho com o acervo Lumbra completo.

### CAISSA 1.41 — retomada do acervo Figshare
- Downloads históricos incompletos são guardados em arquivo parcial vinculado ao MD5 da edição. O pacote alternativo pode continuar o mesmo arquivo quando o servidor oferece HTTP Range válido; caso contrário reinicia. O MD5 e o tamanho são conferidos integralmente antes de importar. Pausa e erro de conexão preservam bytes já gravados. O Lumbra continua exigindo download autorizado no site oficial.

### CAISSA 1.42 — Lumbra sem duplicar o arquivo compactado
- Em Acervo e backups → Lumbra, informe o caminho absoluto de um PGN/ZIP/7z obtido legalmente e confirme CC BY-NC 4.0. A importação lê diretamente do disco escolhido, sem criar uma segunda cópia no SSD; o original nunca é modificado. Se a importação parar, selecione o mesmo arquivo: o processamento reinicia a leitura e os digests existentes evitam reinserção. Não é retomada por posição do arquivo nem download automatizado da fonte.

### CAISSA 1.43 — catálogo rápido de jogadores e torneios
- Um catálogo incremental de nomes e eventos, separado dos PGNs, agrega contagens por fonte e período em lotes. A pesquisa usa o catálogo e informa se a cobertura ainda é parcial. Nomes preservam grafia original e busca normalizada; IDs FIDE ficam em consulta adicional para não atrasar o autocomplete. Alterações em registros anteriores invalidam o catálogo derivado. Nenhuma partida original é modificada. O benchmark de 13 milhões passa a medir também a construção desse catálogo e a consulta subsequente.

### CAISSA 1.44 — manutenção não destrutiva
- Em Acervo e backups → Armazenamento e HD externo → Manutenção segura, a auditoria executa quick_check em conexão somente leitura e calcula páginas livres reutilizáveis pelo SQLite. A exportação compactada usa VACUUM INTO em um novo arquivo, verifica o resultado e mantém o banco original. Não há substituição automática do banco ativo ou exclusão de registros. Não é uma recuperação automática de corrupção.

### CAISSA 1.45 — exportação PGN em massa
- Em Biblioteca → Partidas → Exportar em massa, escolha intervalo e quantidade (até 50 mil por arquivo). Usa a última pesquisa concluída, incluindo ordenação e agrupamento de possíveis duplicatas. O servidor prepara o PGN em arquivo temporário com leitura em lotes e preserva os cabeçalhos originais, sem alterar o banco. Para acervos maiores, exporte intervalos sucessivos. Os resultados podem mudar entre exportações se o acervo for atualizado; pause a coleta para maior consistência. Respeite a licença de cada fonte.

### CAISSA 1.46 — preparação de adversários
- O perfil selecionado exibe pontuação por cor (vitória + metade de empate), resultados, aberturas ECO por cor, adversários frequentes e evolução do Elo registrado. Respeita fonte, torneio exato e período; outros filtros não integram o perfil. Botões aplicam filtros à lista de partidas. Estatísticas são por registros disponíveis, podendo incluir equivalências entre fontes; não representam um rating oficial ou probabilidade futura.


### CAISSA 1.47 — busca de posições e importação do acervo

- Em **Posições e aberturas**, filtre por torneio, ano e rodada. A busca exata usa o índice para as partidas já processadas e lê os PGNs restantes em lotes. A opção de busca rápida restringe o resultado às partidas indexadas.
- No Lumbra, ZIP e 7z com vários PGNs mostram totais acumulados de partidas examinadas, novas, duplicadas e inválidas. A leitura direta também aceita extensões em maiúsculas.
- A auditoria de possíveis duplicatas exige a mesma data completa, além da assinatura de jogadores, posição inicial, lances e resultado. A revisão dos candidatos preserva os registros e seus estudos.
- No Windows, o instalador do Stockfish 19 usa tamanho e SHA-256 fixados para a versão oficial, sem precisar consultar a API do GitHub antes de baixar.


### CAISSA 1.48 — biblioteca e controle dos downloads

- A busca aproxima o botão do campo de pesquisa, reúne ordenação e estado do estudo e leva a paginação para a linha dos resultados.
- Em Acervo e backups → Lichess mensal → Escolher meses para baixar, filtre por ano, mantenha a seleção ao trocar de ano e veja quais meses estão instalados ou na fila. Adicionar meses a uma fila pausada mantém a pausa.
- A pausa mensal vale para o arquivo em andamento. Durante a transferência, os bytes parciais ficam no disco e o download retoma quando o provedor aceita HTTP Range. Durante a importação, o arquivo verificado é reutilizado e os lotes gravados são preservados. Ao retomar, o Caissa relê o PGN e ignora partidas já inseridas.
- Os controles da fila manual e da atualização mensal automática são independentes. A tela mostra o mês em andamento e distingue download de importação.

A 1.48.1 mantém o rótulo junto do campo de pesquisa e coloca os comandos da seleção mensal acima da lista, ao alcance em telas pequenas.


### CAISSA 1.49 — da biblioteca ao tabuleiro

- Use **Baixar partidas** para abrir as fontes. O atalho mensal abre a seleção de meses; Figshare, Lumbra e PGN próprio têm caminhos diretos. A busca usa as partidas já disponíveis no acervo local.
- Exporte o PGN original de uma partida pela lista de resultados ou pelo cabeçalho da análise. Atribuições e cabeçalhos da fonte são preservados.
- Ao abrir uma partida, os controles de profundidade, análise completa e Stockfish ao vivo ficam acima do tabuleiro. As configurações de memória e threads, a importação de outra partida e o resumo com gráfico ficam recolhidos. Voltar à biblioteca mantém resultados, seleção e ponto de rolagem.
- Um PGN aberto por arquivo carrega imediatamente no tabuleiro. Com o acervo vazio, a Biblioteca oferece uma partida curta de exemplo para explorar a análise sem importar uma coleção.


### CAISSA 1.50 — navegação e treino

- O início coloca treino, análise, biblioteca e Academia antes das métricas. Modos complementares e recomendações podem ser abertos quando forem necessários.
- Em telas pequenas, os destinos mais usados ficam em uma linha. **Mais** abre Academia, Progresso e Configurações, com fechamento por Escape.
- A configuração do treino fica acessível antes do tabuleiro no celular. Ao abrir os filtros, o formulário ocupa a área principal.
- No tabuleiro de treino, use Tab para entrar, as setas para navegar nas casas e Enter ou Espaço para selecionar e mover. Escape cancela a seleção.
