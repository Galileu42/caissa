# CAISSA 1.50.13 · Banco de partidas e recuperação

Medições de 18/12/2026. O acervo real utilizado foi uma amostra dos [PGNs do Figshare](https://doi.org/10.6084/m9.figshare.4276523.v1), com atribuição a Schaigorodsky, Perotti e Billoni (2016), CC BY 4.0. A escala de 13 milhões foi simulada. A análise de posições foi medida em uma amostra separada.

## Carga de metadados sintéticos

| Registros | Inserção SQL (s) | Registros/s | Com índices (s) | CPU (s) | CPU média | Pico RSS (MiB) | Banco final (MiB) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100.000 | 0,298 | 335.153 | 1,25 | 1,19 | 95,8% | 26,2 | 49,6 |
| 1.000.000 | 2,404 | 415.930 | 13,41 | 12,79 | 95,3% | 26,2 | 431,8 |
| 5.000.000 | 9,973 | 501.378 | 65,43 | 62,73 | 95,9% | 26,8 | 2.119,6 |
| 13.000.000 | 27,008 | 481.331 | 184,58 | 177,86 | 96,4% | 28,3 | 5.549,4 |

Cada escala começou em um banco novo. Os registros foram inseridos por SQL em lotes de 50 mil com 20 mil nomes de brancas, 17.001 de pretas, 1.501 torneios, datas determinísticas e PGN vazio. A velocidade de inserção exclui a criação posterior dos índices de pesquisa, contadores e catálogos de descoberta. A coluna com índices inclui essas tarefas. A carga sintética não exercita validação de lances, escrita de comentários, indexação de posições ou agrupamento de milhões de assinaturas de lances.

## Pesquisa pela função da biblioteca

Mediana de três chamadas em milissegundos. Em cada execução, o teste pede até 30 resultados, ordenados por data e ID, com o escopo de torneios ativado. A página distante pula 100 mil linhas ou chega à última página completa quando o banco é menor. A consulta de jogador usa o nome exato nas duas cores. O filtro de evento usa o torneio exato e o ano. Os valores incluem conexão, SQL e montagem do resultado. Interface, rede e tempo para digitar no autocompletar ficam de fora.

| Amostra | Jogador | Evento e ano | Mais recentes | Agrupadas | Página distante |
|---|---:|---:|---:|---:|---:|
| 100.000 sintéticos | 0,808 | 0,723 | 0,902 | 0,878 | 3,681 |
| 1.000.000 sintéticos | 1,244 | 0,837 | 0,939 | 0,983 | 3,962 |
| 5.000.000 sintéticos | 2,336 | 0,973 | 0,917 | 0,900 | 4,093 |
| 13.000.000 sintéticos | 4,995 | 1,176 | 1,081 | 1,190 | 4,192 |
| Figshare · 1.50.12 | 13,759 | 6,865 | 91,623 | 76,112 | 235,722 |
| Figshare · 1.50.13 | 4,412 | 1,117 | 0,899 | 0,892 | 4,350 |

A busca nominal em 13 milhões retornou 650 correspondências. A primeira chamada levou 12,958 ms. As seguintes levaram 4,995 e 4,438 ms. A consulta agrupada sintética exercita o caminho sem assinaturas de lances. O tempo total de pesquisa no JSON inclui consultas independentes de conferência, inclusive a contagem completa. Cache e concorrência afetam os resultados.

## Figshare e retomada

O ZIP verificado tem 870.891.090 bytes. As duas execuções usaram os primeiros 100 mil registros em ordem de arquivo, com leitura sequencial, validação de PGNs e filtro de datas. A primeira foi executada com o código da versão 1.50.12. A segunda usou o importador com retomada e reabriu o fluxo após 50.000 registros, dos quais 48.213 tinham sido gravados. Os testes de pesquisa da segunda execução foram repetidos no mesmo banco após ativar o novo índice por origem. A criação desse índice acrescentou 0,015 s à preparação.

| Execução | Lidos | Gravados | Rejeitados | Carga (s) | Lidos/s | Gravados/s | CPU da carga (s) | CPU média | RSS (MiB) | SQLite (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Controle | 100.000 | 97.870 | 2.130 | 300,67 | 332,6 | 325,5 | 293,82 | 97,7% | 39,5 | 146,6 |
| Com pausa | 100.000 | 97.870 | 2.130 | 301,08 | 332,1 | 325,1 | 294,23 | 97,7% | 39,4 | 146,6 |

O SHA-256 das linhas completas de games ordenadas pelo ID, incluindo os PGNs, foi idêntico nas duas execuções. A serialização usada está no script de teste.

`e49bef7d96e4acf5751064557e2a5c1d91d4cb1cd7561b29f0dbea23719680fc`

Em um terceiro teste de 5.000 registros, 4.221 passaram pela validação e 779 foram rejeitados. A segunda importação adicionou zero. Os 4.221 tiveram metadados e posições indexados, sem erro adicional. A indexação levou 18,88 s e o banco ocupou 30.769.152 bytes. O tempo e o espaço de um acervo completo com lances e posições continuam em aberto.

### Lichess e arquivos parciais

O manifesto recebido tinha 83 arquivos mensais, de janeiro de 2020 a novembro de 2026. Na prova de rede de janeiro de 2020, a retomada começou no byte 8.192. O servidor retornou HTTP 206 e a faixa 8.192 a 628.585. O SHA-256 do arquivo completo coincidiu com o manifesto. A importação aceitou 857 e rejeitou 95. As falhas de rede, mudança de versão, respostas HTTP 200, 206 e 416 e retomada de exercícios foram verificadas também com respostas simuladas. Os exercícios usam um identificador de versão para a retomada e SHA-256 local para conferir a cópia em cache.

Nos pacotes mensais e no Figshare, o ponto de retomada é gravado na mesma transação das partidas. Arquivos compactados ainda precisam ser descompactados sequencialmente até esse ponto. A leitura não repete a validação dos lances dos lotes confirmados. Um arquivo mensal com hash novo é examinado de novo e os registros idênticos são ignorados. Não houve importação integral da Lumbra. A obtenção continua condicionada ao aceite pessoal da licença na fonte.

## Transferência e integridade

Em volumes Linux distintos, uma cópia da biblioteca com 97.870 partidas reais foi transferida para um sistema de arquivos em memória. Foram conferidos o conteúdo completo dos registros, a coleção, a anotação, a análise de teste, a análise incompleta e os ajustes de indexação. O perfil com preferências permaneceu na origem e foi relido. A desconexão simulada impediu a abertura de um banco vazio. A reconexão restabeleceu a biblioteca correta. A origem foi preservada. A duração da cópia em memória não estima velocidade de um HD USB.

Os testes adicionais cobrem espaço insuficiente, troca de banco no mesmo caminho, reversão do caminho após falha, referência de PGN ausente e falha ao gravar o ponto de retomada. Os quatro bancos sintéticos e as duas amostras reais passaram por PRAGMA quick_check. Isso verifica a estrutura SQLite. A correção enxadrística e a procedência de todas as partidas são questões separadas.

## Reprodução

Linux x86-64, AMD EPYC 9V74, 9 processadores lógicos visíveis, 9,73 GiB de RAM visível, Python 3.12.16 e SQLite 3.55.0. CPU média é tempo de CPU do processo dividido pelo tempo decorrido, com 100% equivalente a um processador lógico. O pico RSS exclui cache de disco do sistema, navegador e motor. O tamanho final corresponde aos arquivos SQLite após fechar as conexões. Os testes reais rodaram em paralelo com parte da série sintética. Não houve medição no notebook do usuário.

Na raiz do repositório, use Python 3.12 com psutil, python-chess e zstandard. Reserve 10 GiB livres para a escala maior e espaço separado para o [ZIP opcional](https://github.com/Galileu42/caissa/releases/tag/data-historical-v1). Cada comando cria um banco temporário separado. O script recusa arquivos históricos com SHA-256 diferente da edição esperada.

```sh
python scripts/benchmark_scale.py --rows 100000
python scripts/benchmark_scale.py --rows 1000000
python scripts/benchmark_scale.py --rows 5000000
python scripts/benchmark_scale.py --rows 13000000
python scripts/benchmark_scale.py --rows 100000 --figshare figshare-4276523-v1.zip
python scripts/benchmark_scale.py --rows 100000 --figshare figshare-4276523-v1.zip --pause-at 50000
python scripts/benchmark_figshare.py figshare-4276523-v1.zip --records 5000
```

Para reproduzir o controle, copie apenas o script de escala para uma cópia limpa do código da versão 1.50.12 e execute a variante sem pausa. As [medições por etapa](benchmark_1.50.13.json) incluem os tempos individuais e os valores em bytes.
