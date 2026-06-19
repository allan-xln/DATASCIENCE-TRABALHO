-- Municipios com maior percentual de amostras com presenca de E. coli.
SELECT
    municipio,
    sigla_uf,
    total_amostras_sisagua,
    ecoli_presente_pct,
    atendimento_esgoto_pct,
    perdas_distribuicao_pct
FROM municipios_qualidade_agua
WHERE possui_dados_sisagua = 1
ORDER BY ecoli_presente_pct DESC
LIMIT 10;

-- Resumo por regiao.
SELECT
    regiao,
    COUNT(*) AS municipios,
    SUM(total_amostras_sisagua) AS amostras,
    ROUND(AVG(ecoli_presente_pct), 2) AS media_ecoli_presente_pct,
    ROUND(AVG(atendimento_esgoto_pct), 2) AS media_atendimento_esgoto_pct
FROM municipios_qualidade_agua
GROUP BY regiao
ORDER BY regiao;
