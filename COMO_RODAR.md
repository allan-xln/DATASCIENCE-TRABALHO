# Como rodar

Entre na pasta do projeto:

```bash
cd /home/allan/Documentos/Facul/DataScience/Trabalho
```

Rode em sequência:

```bash
./setup.sh
./run_pipeline.sh
./run_app.sh
```

Abra no navegador:

- Dashboard: http://localhost:5174
- API/documentação: http://localhost:8010/docs

Se precisar parar o sistema:

```bash
./stop_app.sh
```

Se as portas 8010 ou 5174 estiverem ocupadas por outro projeto:

```bash
API_PORT=8011 FRONT_PORT=5175 ./run_app.sh
```

## O que cada comando faz

- `./setup.sh`: instala tudo que o projeto precisa.
- `./run_pipeline.sh`: prepara os dados e gera CSV, JSON, SQL e SQLite.
- `./run_app.sh`: inicia a API e o dashboard.
- `./stop_app.sh`: encerra API e dashboard quando foram iniciados pelo projeto.

## Atualizar os dados

Para baixar as fontes novamente:

```bash
./run_pipeline.sh --force-download
```

## Arquivos gerados

- `data/processed/municipios_qualidade_agua_2024.csv`
- `data/processed/municipios_qualidade_agua_2024.json`
- `data/processed/municipios_qualidade_agua_2024.sql`
- `data/database/qualidade_agua.db`
