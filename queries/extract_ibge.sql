SELECT
    m.id_municipio,
    m.id_municipio_6,
    m.nome AS municipio,
    m.sigla_uf,
    m.nome_uf,
    m.regiao,
    c.populacao_residente_2022,
    c.area_km2,
    c.densidade_demografica
FROM municipios AS m
LEFT JOIN censo_2022 AS c
    ON c.id_municipio = m.id_municipio
ORDER BY m.id_municipio;
