#!/usr/bin/env python3
"""
ETL de qualidade da agua nos 100 municipios do Ranking do Saneamento.

O que este script faz:
1. Baixa automaticamente as fontes oficiais.
2. Extrai dados dos PDFs do Ranking do Saneamento.
3. Lê dados do IBGE em JSON e transforma em banco SQLite de estagio.
4. Lê o CSV do SISAGUA dentro de um ZIP e agrega indicadores por municipio.
5. Junta Ranking + IBGE + SISAGUA pelo codigo IBGE.
6. Exporta o resultado em CSV, JSON, SQLite e SQL.
7. Valida se a saida final esta consistente.
"""

# Permite usar anotacoes de tipo mais modernas mesmo em versoes anteriores do Python.
from __future__ import annotations

# argparse: permite receber parametros pelo terminal, como --force-download.
import argparse

# csv: leitura e escrita de arquivos CSV.
import csv

# gzip: trata resposta HTTP compactada, caso o servidor envie gzip.
import gzip

# io: ajuda a converter arquivo binario em texto, usado no CSV dentro do ZIP.
import io

# json: leitura e escrita de arquivos JSON.
import json

# math: usado para validar numeros finitos e evitar valores invalidos.
import math

# re: expressoes regulares, usadas para extrair linhas e numeros dos PDFs.
import re

# shutil: copia dados de uma resposta HTTP para arquivo local em blocos.
import shutil

# sqlite3: cria e manipula bancos SQLite.
import sqlite3

# time: mede o tempo total de execucao do pipeline.
import time

# unicodedata: remove acentos dos nomes para comparar municipios com mais seguranca.
import unicodedata

# urllib.request: baixa arquivos diretamente pelas URLs.
import urllib.request

# zipfile: abre o ZIP do SISAGUA.
import zipfile

# defaultdict: cria dicionarios com valores padrao automaticamente.
from collections import defaultdict

# datetime/timezone: registra inicio e fim da execucao em UTC.
from datetime import datetime, timezone

# Path: forma moderna e segura de trabalhar com caminhos de arquivos.
from pathlib import Path

# Any e Iterable: usados apenas para tipagem do codigo.
from typing import Any, Iterable

# pypdf: biblioteca usada para extrair texto dos PDFs.
from pypdf import PdfReader


# Pasta raiz do projeto, ou seja, a pasta onde este arquivo .py esta salvo.
ROOT = Path(__file__).resolve().parent

# Pasta para salvar arquivos brutos baixados da internet.
RAW_DIR = ROOT / "data" / "raw"

# Pasta para salvar arquivos ja processados.
PROCESSED_DIR = ROOT / "data" / "processed"

# Pasta para salvar bancos SQLite.
DATABASE_DIR = ROOT / "data" / "database"

# Pasta onde deve existir a consulta SQL extract_ibge.sql.
QUERY_DIR = ROOT / "queries"


# Links diretos usados pelo ETL.
# Nao ha web scraping de pagina HTML: o codigo baixa arquivos/APIs diretamente.
URLS = {
    "ranking_resumo_pdf": (
        "https://tratabrasil.org.br/wp-content/uploads/2026/03/Tabela-resumo.pdf"
    ),
    "ranking_completo_pdf": (
        "https://tratabrasil.org.br/wp-content/uploads/2026/03/Tabela-completa.pdf"
    ),
    "sisagua_csv_zip": (
        "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SISAGUA/"
        "vigilancia_parametros_basicos_2024_csv.zip"
    ),
    "ibge_municipios_api": (
        "https://servicodados.ibge.gov.br/api/v1/localidades/municipios"
    ),
    "ibge_censo_api": (
        "https://apisidra.ibge.gov.br/values/t/4714/n6/all/"
        "v/93,614,6318/p/2022?formato=json"
    ),
}


# Define onde cada fonte baixada sera salva localmente.
RAW_FILES = {
    "ranking_resumo_pdf": RAW_DIR / "ranking_saneamento_2026_resumo.pdf",
    "ranking_completo_pdf": RAW_DIR / "ranking_saneamento_2026_completo.pdf",
    "sisagua_csv_zip": RAW_DIR / "sisagua_vigilancia_parametros_basicos_2024_csv.zip",
    "ibge_municipios_api": RAW_DIR / "ibge_municipios.json",
    "ibge_censo_api": RAW_DIR / "ibge_censo_2022.json",
}


# Arquivos finais gerados pelo pipeline.
FINAL_CSV = PROCESSED_DIR / "municipios_qualidade_agua_2024.csv"
FINAL_JSON = PROCESSED_DIR / "municipios_qualidade_agua_2024.json"
FINAL_SQL = PROCESSED_DIR / "municipios_qualidade_agua_2024.sql"
FINAL_DB = DATABASE_DIR / "qualidade_agua.db"

# Banco temporario usado para materializar os dados do IBGE antes da consulta SQL.
STAGING_DB = DATABASE_DIR / "ibge_staging.db"

# Dump SQL do banco temporario do IBGE.
STAGING_SQL_DUMP = RAW_DIR / "ibge_staging.sql"


# Colunas extraidas dos PDFs do Ranking do Saneamento.
RANKING_FIELDS = [
    "id_municipio",
    "id_municipio_6",
    "municipio",
    "sigla_uf",
    "ranking_2026",
    "populacao_ranking_2024",
    "atendimento_agua_pct",
    "atendimento_esgoto_pct",
    "tratamento_esgoto_pct",
    "investimento_total_2020_2024_milhoes",
    "investimento_medio_per_capita",
    "perdas_distribuicao_pct",
    "perdas_por_ligacao_l_dia",
]


# Colunas calculadas a partir do CSV do SISAGUA.
SISAGUA_FIELDS = [
    "id_municipio",
    "id_municipio_6",
    "possui_dados_sisagua",
    "total_analises_sisagua",
    "total_amostras_sisagua",
    "analises_ecoli",
    "ecoli_presente",
    "ecoli_presente_pct",
    "analises_coliformes_totais",
    "coliformes_presentes",
    "coliformes_presentes_pct",
    "analises_turbidez_numericas",
    "turbidez_media_ut",
    "turbidez_acima_5_ut",
    "turbidez_acima_5_ut_pct",
    "analises_cloro_numericas",
    "cloro_medio_mg_l",
    "cloro_abaixo_0_2_mg_l",
    "cloro_abaixo_0_2_mg_l_pct",
    "cloro_fora_0_2_a_5_mg_l",
    "cloro_fora_0_2_a_5_mg_l_pct",
    "analises_ph_numericas",
    "ph_medio",
]


# Colunas vindas do IBGE.
IBGE_FIELDS = [
    "id_municipio",
    "id_municipio_6",
    "municipio",
    "sigla_uf",
    "nome_uf",
    "regiao",
    "populacao_residente_2022",
    "area_km2",
    "densidade_demografica",
]


# Colunas da base final, juntando Ranking + IBGE + SISAGUA.
FINAL_FIELDS = [
    "id_municipio",
    "id_municipio_6",
    "municipio",
    "sigla_uf",
    "nome_uf",
    "regiao",
    "ano_referencia",
    "ranking_2026",
    "populacao_ranking_2024",
    "populacao_residente_2022",
    "area_km2",
    "densidade_demografica",
    "atendimento_agua_pct",
    "atendimento_esgoto_pct",
    "tratamento_esgoto_pct",
    "investimento_total_2020_2024_milhoes",
    "investimento_medio_per_capita",
    "perdas_distribuicao_pct",
    "perdas_por_ligacao_l_dia",
    "possui_dados_sisagua",
    "total_analises_sisagua",
    "total_amostras_sisagua",
    "analises_ecoli",
    "ecoli_presente",
    "ecoli_presente_pct",
    "analises_coliformes_totais",
    "coliformes_presentes",
    "coliformes_presentes_pct",
    "analises_turbidez_numericas",
    "turbidez_media_ut",
    "turbidez_acima_5_ut",
    "turbidez_acima_5_ut_pct",
    "analises_cloro_numericas",
    "cloro_medio_mg_l",
    "cloro_abaixo_0_2_mg_l",
    "cloro_abaixo_0_2_mg_l_pct",
    "cloro_fora_0_2_a_5_mg_l",
    "cloro_fora_0_2_a_5_mg_l_pct",
    "analises_ph_numericas",
    "ph_medio",
]


def log(message: str) -> None:
    """Mostra mensagens padronizadas no terminal."""

    print(f"[ETL] {message}", flush=True)


def ensure_dirs() -> None:
    """Cria todas as pastas usadas pelo projeto."""

    for directory in (RAW_DIR, PROCESSED_DIR, DATABASE_DIR, QUERY_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def download(url: str, destination: Path, force: bool = False) -> None:
    """
    Baixa uma fonte da internet.

    Se o arquivo ja existir e force=False, ele reaproveita o arquivo local.
    Se force=True, ele baixa novamente.
    """

    # Se o arquivo ja existe e nao esta vazio, evita baixar de novo.
    if destination.exists() and destination.stat().st_size > 0 and not force:
        log(f"Usando arquivo existente: {destination.relative_to(ROOT)}")
        return

    # Garante que a pasta de destino exista antes de salvar o arquivo.
    destination.parent.mkdir(parents=True, exist_ok=True)

    # Baixa primeiro para .part, evitando deixar arquivo final corrompido.
    tmp = destination.with_suffix(destination.suffix + ".part")

    # Cria uma requisicao HTTP com User-Agent simples para evitar bloqueios basicos.
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 ETL academico"},
    )

    log(f"Baixando {url}")

    # Abre a URL e salva o conteudo em arquivo binario.
    with urllib.request.urlopen(request, timeout=120) as response, tmp.open("wb") as output:
        # Se o servidor enviar gzip, descompacta durante o download.
        source = (
            gzip.GzipFile(fileobj=response)
            if response.headers.get("Content-Encoding", "").lower() == "gzip"
            else response
        )

        # Copia em blocos de 1 MB para lidar melhor com arquivos grandes.
        shutil.copyfileobj(source, output, length=1024 * 1024)

    # Quando termina corretamente, troca o .part pelo arquivo final.
    tmp.replace(destination)

    log(f"Baixado: {destination.relative_to(ROOT)} ({destination.stat().st_size:,} bytes)")


def download_sources(force: bool = False) -> None:
    """Baixa todas as fontes definidas em URLS."""

    for key, destination in RAW_FILES.items():
        download(URLS[key], destination, force=force)


def normalize_key(text: str) -> str:
    """
    Padroniza texto para comparacao.

    Exemplo:
    'São José' vira 'sao jose'.
    """

    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", ascii_text).strip().casefold()


def br_number(value: str, integer: bool = False) -> int | float | None:
    """
    Converte numero no formato brasileiro para numero Python.

    Exemplo:
    '1.234,56' vira 1234.56.
    """

    cleaned = value.strip().replace(".", "").replace(",", ".")

    # Trata vazio e N/A como valor ausente.
    if not cleaned or cleaned.upper() == "N/A":
        return None

    try:
        return int(float(cleaned)) if integer else float(cleaned)
    except ValueError:
        return None


def round_or_none(value: float | None, digits: int = 4) -> float | None:
    """Arredonda um numero, mas preserva None quando nao houver valor."""

    if value is None or not math.isfinite(value):
        return None

    return round(value, digits)


def pct(numerator: int, denominator: int) -> float | None:
    """Calcula percentual com seguranca contra divisao por zero."""

    if denominator == 0:
        return None

    return round(100.0 * numerator / denominator, 4)


def parse_ranking_pdfs() -> list[dict[str, Any]]:
    """
    Extrai dados dos PDFs do Ranking do Saneamento.

    O PDF completo fornece o codigo IBGE.
    O PDF resumo fornece ranking e indicadores principais.
    """

    log("Extraindo tabelas dos PDFs do Ranking do Saneamento")

    # Dicionario para relacionar municipio + UF ao codigo IBGE.
    codes: dict[tuple[str, str], str] = {}

    # Regex para encontrar codigo IBGE, municipio e UF no PDF completo.
    code_pattern = re.compile(r"^\s*(\d{7})\s+(.+?)\s{2,}([A-Z]{2})\s{2,}")

    # Le o PDF completo e extrai os codigos IBGE.
    for page in PdfReader(str(RAW_FILES["ranking_completo_pdf"])).pages:
        text = page.extract_text(extraction_mode="layout") or ""

        for line in text.splitlines():
            match = code_pattern.match(line)

            if match:
                code, municipality, uf = match.groups()
                codes[(normalize_key(municipality), uf)] = code

    # Regex para encontrar numeros no formato brasileiro.
    number_pattern = re.compile(
        r"(?<!\S)(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?(?!\S)"
    )

    # Regex para encontrar municipio, UF e ranking no PDF resumo.
    row_pattern = re.compile(r"^\s*(.+?)\s{2,}([A-Z]{2})\s{2,}(\d{1,3})\s{2,}")

    rows: list[dict[str, Any]] = []

    # Le o PDF resumo e extrai as metricas do ranking.
    for page in PdfReader(str(RAW_FILES["ranking_resumo_pdf"])).pages:
        text = page.extract_text(extraction_mode="layout") or ""

        for line in text.splitlines():
            match = row_pattern.match(line)

            # Se a linha nao parece uma linha de municipio, ignora.
            if not match:
                continue

            municipality, uf, ranking = match.groups()

            # Extrai todos os numeros encontrados na linha.
            numbers = [item.group() for item in number_pattern.finditer(line)]

            # Se nao houver numeros suficientes, ignora a linha.
            if len(numbers) < 9:
                continue

            # As ultimas 8 metricas representam os indicadores usados.
            metrics = numbers[-8:]

            # Busca codigo IBGE extraido do PDF completo.
            code = codes.get((normalize_key(municipality), uf))

            if not code:
                raise ValueError(f"Codigo IBGE nao encontrado para {municipality}/{uf}")

            # Monta a linha tratada do ranking.
            rows.append(
                {
                    "id_municipio": code,
                    "id_municipio_6": code[:6],
                    "municipio": municipality.strip(),
                    "sigla_uf": uf,
                    "ranking_2026": int(ranking),
                    "populacao_ranking_2024": br_number(metrics[0], integer=True),
                    "atendimento_agua_pct": br_number(metrics[1]),
                    "atendimento_esgoto_pct": br_number(metrics[2]),
                    "tratamento_esgoto_pct": br_number(metrics[3]),
                    "investimento_total_2020_2024_milhoes": br_number(metrics[4]),
                    "investimento_medio_per_capita": br_number(metrics[5]),
                    "perdas_distribuicao_pct": br_number(metrics[6]),
                    "perdas_por_ligacao_l_dia": br_number(metrics[7]),
                }
            )

    # Ordena pelo ranking.
    rows.sort(key=lambda row: row["ranking_2026"])

    # Valida se realmente foram encontrados os 100 municipios esperados.
    if len(rows) != 100 or len({row["id_municipio"] for row in rows}) != 100:
        raise ValueError(f"Esperados 100 municipios no PDF; encontrados {len(rows)}")

    return rows


def nested_get(data: dict[str, Any], *path: str) -> Any:
    """
    Busca um valor dentro de um dicionario aninhado.

    Exemplo:
    nested_get(item, "microrregiao", "mesorregiao", "UF")
    """

    current: Any = data

    for key in path:
        if not isinstance(current, dict):
            return None

        current = current.get(key)

    return current


def json_load(path: Path) -> Any:
    """Carrega um arquivo JSON em memoria."""

    with path.open("r", encoding="utf-8") as source:
        return json.load(source)


def materialize_ibge_staging() -> None:
    """
    Transforma os JSONs do IBGE em um banco SQLite temporario.

    Isso facilita consultar os dados depois usando SQL.
    """

    log("Materializando respostas das APIs do IBGE no banco SQL de estagio")

    # Carrega JSON de municipios e JSON do SIDRA/Censo.
    municipalities = json_load(RAW_FILES["ibge_municipios_api"])
    sidra = json_load(RAW_FILES["ibge_censo_api"])

    # Guarda dados do censo por codigo de municipio.
    censo: dict[str, dict[str, Any]] = defaultdict(dict)

    # O primeiro item do SIDRA costuma ser cabecalho, por isso usa sidra[1:].
    for item in sidra[1:]:
        code = item.get("D1C")
        variable = item.get("D2C")
        raw_value = item.get("V")

        if not code:
            continue

        # Trata valores ausentes comuns em bases publicas.
        value = None if raw_value in (None, "", "-", "..", "...") else float(raw_value)

        # Codigo 93: populacao residente.
        if variable == "93":
            censo[code]["populacao_residente_2022"] = int(value) if value is not None else None

        # Codigo 6318: area em km2.
        elif variable == "6318":
            censo[code]["area_km2"] = value

        # Codigo 614: densidade demografica.
        elif variable == "614":
            censo[code]["densidade_demografica"] = value

    # Remove banco de estagio antigo, se existir.
    if STAGING_DB.exists():
        STAGING_DB.unlink()

    # Cria novo banco de estagio.
    connection = sqlite3.connect(STAGING_DB)

    # Tabela de municipios.
    connection.execute(
        """
        CREATE TABLE municipios (
            id_municipio TEXT PRIMARY KEY,
            id_municipio_6 TEXT NOT NULL,
            nome TEXT NOT NULL,
            sigla_uf TEXT,
            nome_uf TEXT,
            regiao TEXT
        )
        """
    )

    # Tabela de dados do censo.
    connection.execute(
        """
        CREATE TABLE censo_2022 (
            id_municipio TEXT PRIMARY KEY,
            populacao_residente_2022 INTEGER,
            area_km2 REAL,
            densidade_demografica REAL
        )
        """
    )

    # Prepara linhas da tabela municipios.
    municipality_rows = []

    for item in municipalities:
        # Tenta pegar UF pela estrutura antiga da API.
        uf = nested_get(item, "microrregiao", "mesorregiao", "UF")

        # Se nao encontrar, tenta pela estrutura nova.
        if not uf:
            uf = nested_get(item, "regiao-imediata", "regiao-intermediaria", "UF")

        code = str(item["id"])

        municipality_rows.append(
            (
                code,
                code[:6],
                item["nome"],
                uf.get("sigla") if uf else None,
                uf.get("nome") if uf else None,
                nested_get(uf or {}, "regiao", "nome"),
            )
        )

    # Insere municipios no banco.
    connection.executemany(
        "INSERT INTO municipios VALUES (?, ?, ?, ?, ?, ?)",
        municipality_rows,
    )

    # Insere dados do censo no banco.
    connection.executemany(
        "INSERT INTO censo_2022 VALUES (?, ?, ?, ?)",
        [
            (
                code,
                values.get("populacao_residente_2022"),
                values.get("area_km2"),
                values.get("densidade_demografica"),
            )
            for code, values in censo.items()
        ],
    )

    connection.commit()

    # Gera um dump SQL do banco de estagio para rastreabilidade.
    with STAGING_SQL_DUMP.open("w", encoding="utf-8") as dump:
        for line in connection.iterdump():
            dump.write(line + "\n")

    connection.close()


def extract_ibge_via_sql(target_codes: set[str]) -> list[dict[str, Any]]:
    """
    Executa uma query SQL no banco de estagio do IBGE.

    A query deve estar em queries/extract_ibge.sql.
    """

    log("Extraindo dados do banco de estagio com consulta SQL")

    # Le a consulta SQL externa.
    query = (QUERY_DIR / "extract_ibge.sql").read_text(encoding="utf-8")

    connection = sqlite3.connect(STAGING_DB)

    # Faz as linhas voltarem como sqlite3.Row para facilitar converter em dict.
    connection.row_factory = sqlite3.Row

    # Executa a query e filtra apenas os municipios do Ranking.
    rows = [
        dict(row)
        for row in connection.execute(query)
        if row["id_municipio"] in target_codes
    ]

    connection.close()

    # Valida se todos os municipios do ranking foram encontrados no IBGE.
    if len(rows) != len(target_codes):
        raise ValueError(
            f"Esperados {len(target_codes)} municipios do IBGE; encontrados {len(rows)}"
        )

    return rows


def parse_decimal(value: str) -> float | None:
    """
    Converte numero decimal do SISAGUA para float.

    Ignora valores textuais que nao representam numero medido.
    """

    cleaned = value.strip().replace(",", ".")

    if not cleaned or cleaned.upper() in {"MENOR_LQ", "MENOR_LD", "N/A"}:
        return None

    try:
        number = float(cleaned)
    except ValueError:
        return None

    return number if math.isfinite(number) else None


def new_sisagua_stats() -> dict[str, Any]:
    """Cria a estrutura inicial dos acumuladores do SISAGUA."""

    return {
        "total_analises_sisagua": 0,
        "sample_ids": set(),
        "analises_ecoli": 0,
        "ecoli_presente": 0,
        "analises_coliformes_totais": 0,
        "coliformes_presentes": 0,
        "analises_turbidez_numericas": 0,
        "turbidez_soma": 0.0,
        "turbidez_acima_5_ut": 0,
        "analises_cloro_numericas": 0,
        "cloro_soma": 0.0,
        "cloro_abaixo_0_2_mg_l": 0,
        "cloro_fora_0_2_a_5_mg_l": 0,
        "analises_ph_numericas": 0,
        "ph_soma": 0.0,
    }


def aggregate_sisagua(ranking_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Lê o CSV do SISAGUA dentro do ZIP e agrega indicadores por municipio.

    O processamento e feito em streaming, linha por linha,
    para nao carregar um CSV grande inteiro na memoria.
    """

    log("Agregando o CSV do SISAGUA em streaming")

    # Mapeia codigo IBGE de 6 digitos para codigo IBGE de 7 digitos.
    code6_to_code7 = {
        row["id_municipio_6"]: row["id_municipio"]
        for row in ranking_rows
    }

    # Cria acumuladores para cada municipio do ranking.
    stats = {
        code7: new_sisagua_stats()
        for code7 in code6_to_code7.values()
    }

    # Abre o ZIP baixado do SISAGUA.
    with zipfile.ZipFile(RAW_FILES["sisagua_csv_zip"]) as archive:
        # Pega o primeiro arquivo dentro do ZIP.
        csv_name = archive.namelist()[0]

        # Abre o CSV interno como binario e converte para texto latin-1.
        with archive.open(csv_name) as binary, io.TextIOWrapper(
            binary,
            encoding="latin-1",
            newline="",
        ) as text:
            # Le o CSV usando ; como separador.
            reader = csv.DictReader(text, delimiter=";")

            # Processa linha por linha.
            for index, row in enumerate(reader, start=1):
                # Pega o municipio da linha e converte para codigo de 7 digitos.
                code7 = code6_to_code7.get(row.get("CO_MUNICIPIO_IBGE", "").strip())

                # Se o municipio nao esta no Ranking, ignora.
                if not code7:
                    continue

                item = stats[code7]

                # Conta a analise.
                item["total_analises_sisagua"] += 1

                # Guarda o ID da amostra em set para nao duplicar.
                sample_id = row.get("NU_AMOSTRA", "").strip()

                if sample_id:
                    item["sample_ids"].add(sample_id)

                # Parametro analisado e resultado da analise.
                parameter = row.get("PARAMETRO", "").strip()
                result = row.get("RESULTADO", "").strip().upper()

                # Trata Escherichia coli.
                if parameter == "Escherichia coli":
                    item["analises_ecoli"] += 1
                    item["ecoli_presente"] += int(result == "PRESENTE")

                # Trata coliformes totais.
                elif parameter == "Coliformes totais":
                    item["analises_coliformes_totais"] += 1
                    item["coliformes_presentes"] += int(result == "PRESENTE")

                # Trata turbidez.
                elif parameter == "Turbidez (uT)":
                    number = parse_decimal(result)

                    if number is not None:
                        item["analises_turbidez_numericas"] += 1
                        item["turbidez_soma"] += number
                        item["turbidez_acima_5_ut"] += int(number > 5.0)

                # Trata cloro residual livre.
                elif parameter == "Cloro residual livre (mg/L)":
                    number = parse_decimal(result)

                    if number is not None:
                        item["analises_cloro_numericas"] += 1
                        item["cloro_soma"] += number
                        item["cloro_abaixo_0_2_mg_l"] += int(number < 0.2)
                        item["cloro_fora_0_2_a_5_mg_l"] += int(
                            number < 0.2 or number > 5.0
                        )

                # Trata pH.
                elif parameter == "pH":
                    number = parse_decimal(result)

                    if number is not None:
                        item["analises_ph_numericas"] += 1
                        item["ph_soma"] += number

                # Mostra progresso a cada 1 milhao de linhas processadas.
                if index % 1_000_000 == 0:
                    log(f"{index:,} linhas do SISAGUA processadas")

    output = []

    # Transforma acumuladores em linhas finais por municipio.
    for code7, item in stats.items():
        turbidity_count = item["analises_turbidez_numericas"]
        chlorine_count = item["analises_cloro_numericas"]
        ph_count = item["analises_ph_numericas"]

        output.append(
            {
                "id_municipio": code7,
                "id_municipio_6": code7[:6],
                "possui_dados_sisagua": int(item["total_analises_sisagua"] > 0),
                "total_analises_sisagua": item["total_analises_sisagua"],
                "total_amostras_sisagua": len(item["sample_ids"]),
                "analises_ecoli": item["analises_ecoli"],
                "ecoli_presente": item["ecoli_presente"],
                "ecoli_presente_pct": pct(
                    item["ecoli_presente"],
                    item["analises_ecoli"],
                ),
                "analises_coliformes_totais": item["analises_coliformes_totais"],
                "coliformes_presentes": item["coliformes_presentes"],
                "coliformes_presentes_pct": pct(
                    item["coliformes_presentes"],
                    item["analises_coliformes_totais"],
                ),
                "analises_turbidez_numericas": turbidity_count,
                "turbidez_media_ut": round_or_none(
                    item["turbidez_soma"] / turbidity_count
                    if turbidity_count
                    else None
                ),
                "turbidez_acima_5_ut": item["turbidez_acima_5_ut"],
                "turbidez_acima_5_ut_pct": pct(
                    item["turbidez_acima_5_ut"],
                    turbidity_count,
                ),
                "analises_cloro_numericas": chlorine_count,
                "cloro_medio_mg_l": round_or_none(
                    item["cloro_soma"] / chlorine_count
                    if chlorine_count
                    else None
                ),
                "cloro_abaixo_0_2_mg_l": item["cloro_abaixo_0_2_mg_l"],
                "cloro_abaixo_0_2_mg_l_pct": pct(
                    item["cloro_abaixo_0_2_mg_l"],
                    chlorine_count,
                ),
                "cloro_fora_0_2_a_5_mg_l": item["cloro_fora_0_2_a_5_mg_l"],
                "cloro_fora_0_2_a_5_mg_l_pct": pct(
                    item["cloro_fora_0_2_a_5_mg_l"],
                    chlorine_count,
                ),
                "analises_ph_numericas": ph_count,
                "ph_medio": round_or_none(
                    item["ph_soma"] / ph_count
                    if ph_count
                    else None
                ),
            }
        )

    # Ordena por codigo do municipio.
    return sorted(output, key=lambda row: row["id_municipio"])


def merge_sources(
    ranking_rows: list[dict[str, Any]],
    sisagua_rows: list[dict[str, Any]],
    ibge_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Junta Ranking, SISAGUA e IBGE em uma base final.

    A chave usada para unir tudo e o codigo IBGE de 7 digitos.
    """

    # Cria dicionarios por codigo IBGE para facilitar o merge.
    sisagua = {row["id_municipio"]: row for row in sisagua_rows}
    ibge = {row["id_municipio"]: row for row in ibge_rows}

    final_rows = []

    for ranking in ranking_rows:
        code = ranking["id_municipio"]

        # Junta os dados das tres fontes.
        merged = {
            **ranking,
            **ibge.get(code, {}),
            **sisagua.get(code, {}),
            "ano_referencia": 2024,
        }

        # Garante a ordem correta das colunas finais.
        final_rows.append({field: merged.get(field) for field in FINAL_FIELDS})

    return final_rows


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    """Salva linhas em CSV."""

    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, rows: list[dict[str, Any]]) -> None:
    """Salva linhas em JSON formatado."""

    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as output:
        json.dump(rows, output, ensure_ascii=False, indent=2, allow_nan=False)


def sqlite_type(values: Iterable[Any]) -> str:
    """
    Decide o tipo SQLite de uma coluna com base nos valores.

    Retorna TEXT, INTEGER ou REAL.
    """

    non_null = [value for value in values if value is not None]

    if not non_null:
        return "TEXT"

    if all(isinstance(value, int) and not isinstance(value, bool) for value in non_null):
        return "INTEGER"

    if all(
        isinstance(value, (int, float)) and not isinstance(value, bool)
        for value in non_null
    ):
        return "REAL"

    return "TEXT"


def create_table_from_rows(
    connection: sqlite3.Connection,
    table: str,
    rows: list[dict[str, Any]],
    fields: list[str],
) -> None:
    """Cria uma tabela SQLite a partir de uma lista de dicionarios."""

    # Remove tabela antiga, se existir.
    connection.execute(f'DROP TABLE IF EXISTS "{table}"')

    # Monta as definicoes de colunas.
    definitions = ", ".join(
        f'"{field}" {sqlite_type(row.get(field) for row in rows)}'
        for field in fields
    )

    # Cria a tabela.
    connection.execute(f'CREATE TABLE "{table}" ({definitions})')

    # Monta os placeholders (?, ?, ?) para insercao.
    placeholders = ", ".join("?" for _ in fields)

    # Coloca aspas nos nomes das colunas.
    quoted_fields = ", ".join(f'"{field}"' for field in fields)

    # Insere os dados.
    connection.executemany(
        f'INSERT INTO "{table}" ({quoted_fields}) VALUES ({placeholders})',
        [[row.get(field) for field in fields] for row in rows],
    )


def write_final_database(
    ranking_rows: list[dict[str, Any]],
    sisagua_rows: list[dict[str, Any]],
    ibge_rows: list[dict[str, Any]],
    final_rows: list[dict[str, Any]],
    started_at: str,
) -> None:
    """Cria o banco SQLite final com tabelas, metadados e view."""

    FINAL_DB.parent.mkdir(parents=True, exist_ok=True)

    # Remove banco final antigo.
    if FINAL_DB.exists():
        FINAL_DB.unlink()

    connection = sqlite3.connect(FINAL_DB)

    # Cria tabelas com dados intermediarios e tabela final.
    create_table_from_rows(
        connection,
        "ranking_saneamento_pdf",
        ranking_rows,
        RANKING_FIELDS,
    )
    create_table_from_rows(
        connection,
        "sisagua_municipio_csv",
        sisagua_rows,
        SISAGUA_FIELDS,
    )
    create_table_from_rows(
        connection,
        "ibge_municipio_sql",
        ibge_rows,
        IBGE_FIELDS,
    )
    create_table_from_rows(
        connection,
        "municipios_qualidade_agua",
        final_rows,
        FINAL_FIELDS,
    )

    # Cria tabela de metadados do ETL.
    connection.execute(
        """
        CREATE TABLE etl_metadados (
            chave TEXT PRIMARY KEY,
            valor TEXT NOT NULL
        )
        """
    )

    # Metadados ajudam a rastrear a origem e execucao.
    metadata = {
        "inicio_execucao_utc": started_at,
        "fim_execucao_utc": datetime.now(timezone.utc).isoformat(),
        "ano_referencia": "2024",
        "quantidade_municipios": str(len(final_rows)),
        "fonte_ranking_resumo_pdf": URLS["ranking_resumo_pdf"],
        "fonte_ranking_completo_pdf": URLS["ranking_completo_pdf"],
        "fonte_sisagua_csv": URLS["sisagua_csv_zip"],
        "fonte_ibge_municipios_api": URLS["ibge_municipios_api"],
        "fonte_ibge_censo_api": URLS["ibge_censo_api"],
    }

    connection.executemany(
        "INSERT INTO etl_metadados VALUES (?, ?)",
        metadata.items(),
    )

    # Cria uma view resumida com os principais indicadores.
    connection.execute(
        """
        CREATE VIEW vw_resumo_qualidade AS
        SELECT
            id_municipio,
            municipio,
            sigla_uf,
            regiao,
            ranking_2026,
            ecoli_presente_pct,
            coliformes_presentes_pct,
            turbidez_acima_5_ut_pct,
            cloro_fora_0_2_a_5_mg_l_pct,
            atendimento_agua_pct,
            atendimento_esgoto_pct,
            tratamento_esgoto_pct,
            perdas_distribuicao_pct
        FROM municipios_qualidade_agua
        ORDER BY ranking_2026
        """
    )

    connection.commit()

    # Otimiza/compacta o banco SQLite.
    connection.execute("VACUUM")

    connection.close()


def dump_final_database() -> None:
    """Gera um arquivo SQL com todo o conteudo do banco final."""

    connection = sqlite3.connect(FINAL_DB)

    FINAL_SQL.parent.mkdir(parents=True, exist_ok=True)

    with FINAL_SQL.open("w", encoding="utf-8") as output:
        for line in connection.iterdump():
            output.write(line + "\n")

    connection.close()


def validate_outputs(final_rows: list[dict[str, Any]]) -> None:
    """Valida se os arquivos finais foram gerados corretamente."""

    # A saida final precisa ter exatamente 100 municipios.
    if len(final_rows) != 100:
        raise ValueError(
            f"Saida final deveria conter 100 linhas, mas contem {len(final_rows)}"
        )

    # Nao pode haver municipio duplicado.
    if len({row["id_municipio"] for row in final_rows}) != 100:
        raise ValueError("Existem codigos municipais duplicados na saida final")

    # Todo municipio precisa ter passado pela agregacao do SISAGUA.
    if not all(row["total_analises_sisagua"] is not None for row in final_rows):
        raise ValueError("Existem municipios sem agregacao do SISAGUA")

    # Se um municipio nao tem dados SISAGUA, nao pode ter percentual calculado.
    without_sisagua = [
        row
        for row in final_rows
        if row["possui_dados_sisagua"] == 0
    ]

    if any(row["ecoli_presente_pct"] is not None for row in without_sisagua):
        raise ValueError("Municipio sem dados do SISAGUA recebeu percentual indevido")

    # Valida o banco SQLite final.
    connection = sqlite3.connect(FINAL_DB)

    count = connection.execute(
        "SELECT COUNT(*) FROM municipios_qualidade_agua"
    ).fetchone()[0]

    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]

    connection.close()

    if count != 100 or integrity != "ok":
        raise ValueError(
            f"Falha na validacao SQLite: linhas={count}, integridade={integrity}"
        )

    # Valida se o dump SQL consegue ser importado novamente.
    imported = sqlite3.connect(":memory:")

    imported.executescript(FINAL_SQL.read_text(encoding="utf-8"))

    imported_count = imported.execute(
        "SELECT COUNT(*) FROM municipios_qualidade_agua"
    ).fetchone()[0]

    imported.close()

    if imported_count != 100:
        raise ValueError(f"Falha na validacao do dump SQL: linhas={imported_count}")


def run(force_download: bool = False) -> None:
    """Executa o pipeline ETL completo."""

    # Registra inicio da execucao.
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.monotonic()

    # Garante estrutura de pastas.
    ensure_dirs()

    # Baixa ou reaproveita fontes.
    download_sources(force=force_download)

    # Extrai dados do Ranking pelos PDFs.
    ranking_rows = parse_ranking_pdfs()

    # Materializa dados do IBGE em banco temporario.
    materialize_ibge_staging()

    # Pega codigos dos municipios que devem ser mantidos.
    target_codes = {row["id_municipio"] for row in ranking_rows}

    # Extrai dados IBGE via consulta SQL.
    ibge_rows = extract_ibge_via_sql(target_codes)

    # Agrega indicadores do SISAGUA.
    sisagua_rows = aggregate_sisagua(ranking_rows)

    # Junta todas as fontes.
    final_rows = merge_sources(ranking_rows, sisagua_rows, ibge_rows)

    # Salva tabelas intermediarias em CSV.
    write_csv(
        PROCESSED_DIR / "ranking_saneamento_pdf.csv",
        ranking_rows,
        RANKING_FIELDS,
    )
    write_csv(
        PROCESSED_DIR / "sisagua_municipio_csv.csv",
        sisagua_rows,
        SISAGUA_FIELDS,
    )
    write_csv(
        PROCESSED_DIR / "ibge_municipio_sql.csv",
        ibge_rows,
        IBGE_FIELDS,
    )

    # Salva base final em CSV e JSON.
    write_csv(FINAL_CSV, final_rows, FINAL_FIELDS)
    write_json(FINAL_JSON, final_rows)

    # Salva base final em SQLite.
    write_final_database(
        ranking_rows,
        sisagua_rows,
        ibge_rows,
        final_rows,
        started_at,
    )

    # Gera dump SQL do banco final.
    dump_final_database()

    # Valida tudo no final.
    validate_outputs(final_rows)

    # Mostra resumo da execucao.
    elapsed = time.monotonic() - started

    log(f"Pipeline concluido e validado em {elapsed:.1f} segundos")
    log(f"CSV final: {FINAL_CSV.relative_to(ROOT)}")
    log(f"JSON final: {FINAL_JSON.relative_to(ROOT)}")
    log(f"SQL final: {FINAL_SQL.relative_to(ROOT)}")
    log(f"SQLite final: {FINAL_DB.relative_to(ROOT)}")


def main() -> None:
    """Ponto de entrada quando o script e executado pelo terminal."""

    parser = argparse.ArgumentParser(description=__doc__)

    # Parametro opcional para baixar tudo novamente.
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Baixa novamente todas as fontes, mesmo quando ja existem localmente.",
    )

    args = parser.parse_args()

    try:
        run(force_download=args.force_download)
    except Exception as error:
        log(f"ERRO: {error}")
        raise


# Executa o script apenas quando este arquivo for chamado diretamente.
if __name__ == "__main__":
    main()