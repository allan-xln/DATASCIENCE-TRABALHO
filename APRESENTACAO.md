# Apresentação do Projeto

## Tema

Qualidade da água nas cidades brasileiras.

## Responsáveis

- Allan da Silva Pereira
- Matheus Felipe Antunes Pereira

## Resumo

Este projeto trabalha com dados públicos sobre qualidade da água, saneamento e informações municipais. As fontes originais estão em PDF, CSV/ZIP e APIs JSON. O objetivo foi transformar esses dados em uma base única por município, gerar arquivos finais em CSV, JSON, SQL e SQLite, criar uma API e apresentar os resultados em um dashboard.

## Fontes dos dados

| Fonte | Formato | Dados usados |

| SISAGUA - Ministério da Saúde | CSV/ZIP | Análises de água: E. coli, coliformes, turbidez, cloro, pH, amostras e análises. |
| Instituto Trata Brasil | PDF | Ranking de saneamento, atendimento de água, atendimento de esgoto, tratamento de esgoto, perdas e investimentos. |
| IBGE Localidades | API JSON | Código IBGE, município, UF e região. |
| IBGE SIDRA/Censo 2022 | API JSON | População, área territorial e densidade demográfica. |

Links das fontes:

- SISAGUA: https://dadosabertos.saude.gov.br/dataset/sisagua-vigilancia-parametros-basicos
- Instituto Trata Brasil: https://tratabrasil.org.br/ranking-do-saneamento-2026/
- IBGE Localidades: https://servicodados.ibge.gov.br/api/docs/localidades
- IBGE SIDRA: https://sidra.ibge.gov.br/tabela/4714

## Fluxo dos arquivos

```text
setup.sh
  prepara Python, FastAPI, pipeline e React

run_pipeline.sh
  executa pipeline.py

pipeline.py
  lê PDF, CSV/ZIP e APIs JSON
  trata e integra os dados pelo código IBGE do município

data/raw/
  guarda os dados originais

data/database/ibge_staging.db
  banco temporário para organizar os dados do IBGE com SQL

data/processed/
  guarda CSVs intermediários e arquivos finais em CSV, JSON e SQL

data/database/qualidade_agua.db
  banco SQLite final

backend/main.py
  API FastAPI que consulta o SQLite

frontend/src/App.tsx
  dashboard React que consome a API
```

## Tratamento dos dados

No Ranking do Saneamento, o projeto lê os PDFs, extrai os indicadores dos municípios, converte números no padrão brasileiro e organiza dados de água, esgoto, perdas, investimentos e posição no ranking.

No SISAGUA, o projeto abre o CSV dentro do ZIP, agrupa as análises por município e calcula indicadores de qualidade da água, como percentual de E. coli, coliformes, turbidez acima de 5 uT, cloro fora da faixa recomendada e médias de pH, cloro e turbidez.

No IBGE, o projeto salva as respostas das APIs, cria um banco temporário e usa SQL para organizar código IBGE, município, UF, região, população, área e densidade demográfica.

Depois disso, as bases são unidas pelo código IBGE. O resultado final é uma linha por município na tabela `municipios_qualidade_agua`.

## Arquivos finais

| Arquivo | Função |
|---|---|
| `data/processed/municipios_qualidade_agua_2024.csv` | Base final para planilha e exportação. |
| `data/processed/municipios_qualidade_agua_2024.json` | Base final em formato de integração. |
| `data/processed/municipios_qualidade_agua_2024.sql` | Script SQL para recriar a base. |
| `data/database/qualidade_agua.db` | Banco SQLite usado pela API e pelo dashboard. |

## API e dashboard

O dashboard não usa dados falsos. Ele chama a API FastAPI, e a API consulta o banco `data/database/qualidade_agua.db`.

```text
Dashboard React
  chama a API
FastAPI
  consulta o SQLite
SQLite
  retorna os dados tratados
```

Principais rotas:

| Rota | Uso |
|---|---|
| `/api/resumo` | Cards gerais e leitura regional. |
| `/api/regioes` | Filtro de regiões. |
| `/api/municipios` | Gráficos, tabela e filtros. |
| `/api/exportar.csv` | Exportação CSV. |

## Dashboards e dados usados

### Cards do topo

Mostram o resumo da base: municípios analisados, amostras monitoradas, percentual ponderado de E. coli e média de atendimento de água. Esses dados vêm da rota `/api/resumo`.

Eles são importantes porque mostram rapidamente o tamanho da base e o panorama geral do projeto.

### Filtros e exportação

Os filtros permitem buscar município, escolher região e selecionar nível de atenção. O botão `Exportar CSV` chama a rota `/api/exportar.csv` e baixa os dados filtrados.

Essa parte mostra que o dashboard é interativo e que a base tratada pode ser reutilizada fora da tela.

### Municípios por índice de atenção

Este gráfico usa `municipio`, `indice_risco` e `nivel_risco`, vindos da rota `/api/municipios`.

O índice de atenção é calculado na API com indicadores de qualidade da água e saneamento: E. coli, coliformes, turbidez, cloro fora da faixa, atendimento de esgoto e perdas na distribuição. Ele classifica os municípios como `Baixo`, `Atenção`, `Crítico` ou `Sem dados`.

Esse gráfico é importante porque resume vários indicadores em uma comparação simples entre municípios.

### Esgoto × E. coli

Este gráfico relaciona `atendimento_esgoto_pct` no eixo X e `ecoli_presente_pct` no eixo Y. Cada ponto representa um município.

Ele é importante porque ajuda a observar a relação entre infraestrutura de saneamento e presença de E. coli nas análises de água. O gráfico sugere padrões, mas não substitui uma análise estatística ou sanitária oficial.

### Leitura regional

Esta parte usa os dados regionais da rota `/api/resumo`: região, número de amostras, média de E. coli e média de atendimento de esgoto.

Ela é importante porque mostra diferenças entre regiões do Brasil e ajuda a comparar qualidade da água e saneamento em uma escala maior.

### Explorador municipal

A tabela usa dados da rota `/api/municipios`: município, UF, região, risco, amostras, E. coli, atendimento de esgoto, perdas e ranking.

Ela é importante porque permite conferir os dados município por município e validar os gráficos com valores detalhados.

### Detalhe do município

Ao clicar em um município, o dashboard mostra uma visão mais específica com amostras, E. coli, coliformes, turbidez, atendimento de água, atendimento de esgoto, tratamento de esgoto, perdas e índice de atenção.

Essa parte é importante porque transforma a análise geral em uma leitura local.

## Conclusão

O projeto entrega um fluxo completo de dados: coleta de fontes públicas, tratamento, integração, geração de arquivos em vários formatos, banco SQLite, API e dashboard. A análise permite comparar municípios e regiões brasileiras a partir de indicadores de saneamento e qualidade da água.
