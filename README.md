# Data Science - Qualidade da Água nas Cidades Brasileiras

**Integrantes:** Allan da Silva Pereira e Matheus Felipe Antunes Pereira  
**Tema:** qualidade da água nas cidades brasileiras  
**Ano-base integrado:** 2024  

Este projeto aplica um ciclo ETL completo, conforme o enunciado do trabalho: extrai dados de fontes diferentes, trata e integra as bases, gera arquivos finais em vários formatos e apresenta os resultados em um dashboard web.

## Como rodar

```bash
./setup.sh
./run_pipeline.sh
./run_app.sh
```

Depois abra:

- Dashboard: http://localhost:5174
- API/documentação: http://localhost:8010/docs

Para parar o sistema:

```bash
./stop_app.sh
```

Se as portas 8010 ou 5174 estiverem ocupadas por outro projeto:

```bash
API_PORT=8011 FRONT_PORT=5175 ./run_app.sh
```

## O que cada comando faz

| Comando | Função |
|---|---|
| `./setup.sh` | Instala Python, dependências do backend, dependências do pipeline, Node local se necessário e dependências React. Também testa o build do front. |
| `./run_pipeline.sh` | Executa o ETL: baixa/reutiliza fontes, trata dados e gera CSV, JSON, SQL e SQLite. |
| `./run_app.sh` | Sobe a API FastAPI e o dashboard React nas portas 8010 e 5174 por padrão. |
| `./stop_app.sh` | Para a API e o dashboard quando foram iniciados pelo projeto. |

## Relação com o enunciado

| Requisito | Implementação |
|---|---|
| 3 ou mais fontes | SISAGUA, Ranking do Saneamento e IBGE |
| 2 ou mais métodos | PDF, CSV e SQL |
| Transformação | Limpeza, padronização e agregação por município |
| Carga em 3 formatos | CSV, JSON, SQL e SQLite |
| Interface | Dashboard React |
| Tema social | Água e saneamento nos municípios brasileiros |

## Fontes utilizadas

| Fonte | Formato usado | Link |
|---|---|---|
| SISAGUA - Ministério da Saúde | CSV | https://dadosabertos.saude.gov.br/dataset/sisagua-vigilancia-parametros-basicos |
| Ranking do Saneamento - Instituto Trata Brasil | PDF | https://tratabrasil.org.br/ranking-do-saneamento-2026/ |
| IBGE Localidades | API materializada em SQLite | https://servicodados.ibge.gov.br/api/docs/localidades |
| IBGE SIDRA | API materializada em SQLite | https://sidra.ibge.gov.br/tabela/4714 |

## Entrada e saída dos dados

Entrada:

- PDF: Ranking do Saneamento.
- CSV: SISAGUA 2024.
- SQL: dados do IBGE materializados em SQLite e consultados por `queries/extract_ibge.sql`.

Saída:

- `data/processed/municipios_qualidade_agua_2024.csv`
- `data/processed/municipios_qualidade_agua_2024.json`
- `data/processed/municipios_qualidade_agua_2024.sql`
- `data/database/qualidade_agua.db`

## Estrutura principal

```text
pipeline.py                  ETL completo
backend/main.py              API FastAPI
frontend/src/App.tsx         Dashboard React
frontend/src/styles.css      Estilos do dashboard
queries/extract_ibge.sql     Consulta SQL dos dados do IBGE
queries/exemplos_analise.sql Consultas extras
data/raw/                    Fontes originais
data/processed/              Arquivos tratados
data/database/               Bancos SQLite
COMO_RODAR.md                Passo a passo curto
APRESENTACAO.md              Explicação para o professor
```

## Tratamentos realizados

- padronização dos códigos municipais;
- conversão de números no padrão brasileiro;
- integração das fontes pelo código IBGE;
- agregação das análises do SISAGUA por município;
- cálculo de percentuais de E. coli e coliformes;
- cálculo de turbidez acima de 5 uT;
- cálculo de cloro residual abaixo de 0,2 mg/L e fora da faixa de 0,2 a 5 mg/L;
- marcação de municípios sem dados do SISAGUA;
- criação de um índice simples de atenção para comparação no dashboard.

## API

Rotas principais:

- `/api/health`
- `/api/resumo`
- `/api/regioes`
- `/api/municipios`
- `/api/municipios/{id_municipio}`
- `/api/exportar.csv`

O dashboard consome a API, e a API lê o banco `data/database/qualidade_agua.db`.

## Observações

O índice de atenção é exploratório e serve para comparação visual entre municípios. Ele não substitui análise oficial de potabilidade ou vigilância sanitária.

Brasília aparece com `possui_dados_sisagua = 0`, pois não há registros no CSV do SISAGUA 2024 usado no projeto.

## Apresentação sugerida

1. Explicar o tema e o ciclo ETL.
2. Mostrar as fontes: PDF, CSV e SQL.
3. Executar `./run_pipeline.sh`.
4. Mostrar CSV, JSON, SQL e SQLite gerados.
5. Abrir a API em `/docs`.
6. Abrir o dashboard.
7. Usar filtros, abrir um município e exportar CSV.
