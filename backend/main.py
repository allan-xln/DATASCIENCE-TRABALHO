from __future__ import annotations

"""
API FastAPI para consultar os dados tratados de qualidade da agua.

Esta API depende do banco SQLite gerado pelo pipeline ETL:
data/database/qualidade_agua.db

Endpoints principais:
- /api/health: verifica se o banco existe e conta municipios.
- /api/resumo: resumo geral dos dados.
- /api/regioes: lista regioes e UFs disponiveis.
- /api/municipios: lista municipios com filtros, ordenacao e limite.
- /api/municipios/{id_municipio}: detalha um municipio.
- /api/exportar.csv: exporta os dados filtrados em CSV.
"""

# csv: usado para gerar o arquivo CSV no endpoint de exportacao.
import csv

# io: usado para montar o CSV em memoria antes de enviar para download.
import io

# sqlite3: usado para conectar e consultar o banco SQLite.
import sqlite3

# closing: garante que a conexao com o banco seja fechada corretamente.
from contextlib import closing

# Path: forma segura e organizada de montar caminhos de arquivos.
from pathlib import Path

# Any: tipagem generica.
# Literal: limita valores aceitos, como "asc" e "desc".
from typing import Any, Literal

# FastAPI: framework usado para criar a API.
# HTTPException: usado para retornar erros HTTP controlados.
# Query: usado para validar parametros recebidos pela URL.
from fastapi import FastAPI, HTTPException, Query

# CORSMiddleware: libera acesso da API pelo front-end local.
from fastapi.middleware.cors import CORSMiddleware

# StreamingResponse: usado para retornar o CSV como download.
from fastapi.responses import StreamingResponse


# ROOT aponta para a raiz do projeto.
# parents[1] significa: sobe duas pastas a partir deste arquivo.
# Exemplo comum: se este arquivo esta em api/main.py, ROOT sera a pasta do projeto.
ROOT = Path(__file__).resolve().parents[1]

# Caminho do banco SQLite gerado pelo pipeline ETL.
DATABASE = ROOT / "data" / "database" / "qualidade_agua.db"


# Cria a aplicacao FastAPI.
app = FastAPI(
    title="Data Science - Trabalho API",
    description="API dos dados tratados sobre qualidade da água e saneamento.",
    version="1.0.0",
)


# Configuracao de CORS.
# Isso permite que o front-end local acesse a API sem bloqueio do navegador.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    # Libera tambem outras portas locais, util durante desenvolvimento.
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Colunas permitidas para ordenacao.
# Isso evita SQL Injection, pois o usuario nao pode ordenar por qualquer texto.
SORT_COLUMNS = {
    "ranking_2026",
    "municipio",
    "ecoli_presente_pct",
    "coliformes_presentes_pct",
    "turbidez_acima_5_ut_pct",
    "cloro_fora_0_2_a_5_mg_l_pct",
    "atendimento_agua_pct",
    "atendimento_esgoto_pct",
    "tratamento_esgoto_pct",
    "perdas_distribuicao_pct",
    "total_amostras_sisagua",
}


def connect() -> sqlite3.Connection:
    """
    Abre conexao com o banco SQLite.

    Se o banco ainda nao existir, retorna erro 503,
    indicando que o pipeline precisa ser executado antes.
    """

    if not DATABASE.exists():
        raise HTTPException(
            status_code=503,
            detail="Banco não encontrado. Execute ./run_pipeline.sh primeiro.",
        )

    # Cria conexao SQLite.
    connection = sqlite3.connect(DATABASE)

    # Faz as consultas retornarem linhas acessiveis por nome de coluna.
    # Exemplo: row["municipio"] em vez de row[0].
    connection.row_factory = sqlite3.Row

    return connection


def number(value: Any) -> float:
    """
    Converte um valor para float.

    Se o valor for None, retorna 0.0.
    Isso evita erro nos calculos do indice de risco.
    """

    return float(value) if value is not None else 0.0


def enrich(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """
    Enriquece uma linha do banco com indice_risco e nivel_risco.

    Esses campos nao precisam existir no banco.
    Eles sao calculados dinamicamente para a interface.
    """

    # Converte sqlite3.Row para dict comum.
    item = dict(row)

    # Se o municipio nao tem dados do SISAGUA, nao calcula risco.
    if not item.get("possui_dados_sisagua"):
        item["indice_risco"] = None
        item["nivel_risco"] = "Sem dados"
        return item

    # Pontuacao simples para comparar municipios na interface.
    # Quanto maior o score, maior o risco.
    score = (
        # Presenca de E. coli pesa mais no risco.
        min(number(item.get("ecoli_presente_pct")), 40) * 2.2

        # Coliformes totais tambem entram no risco.
        + min(number(item.get("coliformes_presentes_pct")), 100) * 0.35

        # Turbidez acima de 5 uT aumenta risco.
        + min(number(item.get("turbidez_acima_5_ut_pct")), 100) * 0.8

        # Cloro fora da faixa ideal entra com peso menor.
        + min(number(item.get("cloro_fora_0_2_a_5_mg_l_pct")), 100) * 0.15

        # Baixo atendimento de esgoto aumenta risco.
        + max(0.0, 100 - number(item.get("atendimento_esgoto_pct"))) * 0.12

        # Perdas na distribuicao tambem entram na composicao do risco.
        + min(number(item.get("perdas_distribuicao_pct")), 100) * 0.08
    )

    # Limita o score maximo a 100 e arredonda.
    score = round(min(score, 100.0), 2)

    # Adiciona campos calculados ao resultado.
    item["indice_risco"] = score

    # Classifica o risco em faixas simples.
    item["nivel_risco"] = (
        "Crítico"
        if score >= 45
        else "Atenção"
        if score >= 22
        else "Baixo"
    )

    return item


def filters(
    regiao: str | None,
    uf: str | None,
    busca: str | None,
) -> tuple[str, list[Any]]:
    """
    Monta filtros opcionais para as consultas SQL.

    Importante:
    Os valores sao enviados por parametros ?,
    evitando SQL Injection nos filtros.
    """

    clauses: list[str] = []
    parameters: list[Any] = []

    # Filtra por regiao, se informado.
    if regiao:
        clauses.append("regiao = ?")
        parameters.append(regiao.strip())

    # Filtra por UF, se informado.
    if uf:
        clauses.append("sigla_uf = ?")
        parameters.append(uf.strip().upper())

    # Filtra por nome de municipio, se informado.
    if busca:
        clauses.append("municipio LIKE ? COLLATE NOCASE")
        parameters.append(f"%{busca.strip()}%")

    # Se houver filtros, monta WHERE.
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""

    return where, parameters


@app.get("/")
def root() -> dict[str, str]:
    """Endpoint inicial da API."""

    return {
        "projeto": "Data Science - Trabalho",
        "documentacao": "/docs",
        "saude": "/api/health",
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    """
    Verifica se a API esta funcionando e se o banco esta acessivel.

    Retorna tambem a quantidade de municipios na tabela final.
    """

    with closing(connect()) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM municipios_qualidade_agua"
        ).fetchone()[0]

    return {
        "status": "ok",
        "database": str(DATABASE),
        "municipios": count,
    }


@app.get("/api/resumo")
def summary() -> dict[str, Any]:
    """
    Retorna um resumo geral da base.

    Inclui totais, medias e resumo agrupado por regiao.
    """

    with closing(connect()) as connection:
        # Consulta principal com indicadores gerais.
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS municipios,
                SUM(possui_dados_sisagua) AS municipios_com_sisagua,
                SUM(total_amostras_sisagua) AS total_amostras,
                SUM(total_analises_sisagua) AS total_analises,
                SUM(analises_ecoli) AS analises_ecoli,
                SUM(ecoli_presente) AS ecoli_presente,
                ROUND(100.0 * SUM(ecoli_presente) / NULLIF(SUM(analises_ecoli), 0), 2)
                    AS ecoli_presente_pct_ponderado,
                ROUND(AVG(atendimento_agua_pct), 2) AS atendimento_agua_medio_pct,
                ROUND(AVG(atendimento_esgoto_pct), 2) AS atendimento_esgoto_medio_pct
            FROM municipios_qualidade_agua
            """
        ).fetchone()

        # Consulta agrupada por regiao.
        regions = connection.execute(
            """
            SELECT
                regiao,
                COUNT(*) AS municipios,
                SUM(total_amostras_sisagua) AS amostras,
                ROUND(AVG(ecoli_presente_pct), 2) AS ecoli_presente_pct_medio,
                ROUND(AVG(atendimento_esgoto_pct), 2) AS atendimento_esgoto_pct_medio
            FROM municipios_qualidade_agua
            GROUP BY regiao
            ORDER BY regiao
            """
        ).fetchall()

    # Junta o resumo geral com a lista de regioes.
    return {
        **dict(row),
        "regioes": [dict(region) for region in regions],
    }


@app.get("/api/regioes")
def regions() -> dict[str, list[str]]:
    """
    Retorna regioes e UFs disponiveis na base.

    Usado para preencher filtros no front-end.
    """

    with closing(connect()) as connection:
        region_rows = connection.execute(
            """
            SELECT DISTINCT regiao
            FROM municipios_qualidade_agua
            WHERE regiao IS NOT NULL
            ORDER BY regiao
            """
        ).fetchall()

        uf_rows = connection.execute(
            """
            SELECT DISTINCT sigla_uf
            FROM municipios_qualidade_agua
            WHERE sigla_uf IS NOT NULL
            ORDER BY sigla_uf
            """
        ).fetchall()

    return {
        "regioes": [row[0] for row in region_rows],
        "ufs": [row[0] for row in uf_rows],
    }


@app.get("/api/municipios")
def municipalities(
    regiao: str | None = None,
    uf: str | None = None,
    busca: str | None = None,
    ordenar_por: str = "ranking_2026",
    ordem: Literal["asc", "desc"] = "asc",
    limite: int = Query(default=100, ge=1, le=100),
) -> dict[str, Any]:
    """
    Lista municipios com filtros, ordenacao e limite.

    Parametros opcionais:
    - regiao: filtra por regiao.
    - uf: filtra por estado.
    - busca: busca por nome do municipio.
    - ordenar_por: coluna permitida para ordenacao.
    - ordem: asc ou desc.
    - limite: quantidade maxima de registros, entre 1 e 100.
    """

    # Garante que so colunas permitidas sejam usadas no ORDER BY.
    sort = ordenar_por if ordenar_por in SORT_COLUMNS else "ranking_2026"

    # Monta filtros opcionais.
    where, parameters = filters(regiao, uf, busca)

    # Monta consulta.
    # sort e ordem sao controlados/validados antes de entrar na SQL.
    query = (
        f"SELECT * FROM municipios_qualidade_agua{where} "
        f"ORDER BY {sort} {ordem.upper()} LIMIT ?"
    )

    with closing(connect()) as connection:
        rows = connection.execute(query, [*parameters, limite]).fetchall()

    # Enriquece cada linha com indice_risco e nivel_risco.
    data = [enrich(row) for row in rows]

    return {
        "total": len(data),
        "dados": data,
    }


@app.get("/api/municipios/{id_municipio}")
def municipality(id_municipio: str) -> dict[str, Any]:
    """
    Retorna os dados completos de um municipio pelo codigo IBGE.

    Exemplo:
    /api/municipios/4106902
    """

    with closing(connect()) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM municipios_qualidade_agua
            WHERE id_municipio = ?
            """,
            (id_municipio,),
        ).fetchone()

    # Se nao encontrar, retorna 404.
    if row is None:
        raise HTTPException(status_code=404, detail="Município não encontrado")

    return enrich(row)


@app.get("/api/exportar.csv")
def export_csv(
    regiao: str | None = None,
    uf: str | None = None,
    busca: str | None = None,
) -> StreamingResponse:
    """
    Exporta os dados filtrados em CSV.

    O CSV inclui tambem os campos calculados:
    - indice_risco
    - nivel_risco
    """

    # Reaproveita os mesmos filtros da listagem.
    where, parameters = filters(regiao, uf, busca)

    with closing(connect()) as connection:
        rows = [
            enrich(row)
            for row in connection.execute(
                f"""
                SELECT *
                FROM municipios_qualidade_agua{where}
                ORDER BY ranking_2026
                """,
                parameters,
            ).fetchall()
        ]

    # Monta o CSV em memoria.
    output = io.StringIO()

    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # utf-8-sig ajuda o Excel a abrir acentos corretamente.
    content = output.getvalue().encode("utf-8-sig")

    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="qualidade_agua_municipios.csv"'
        },
    )