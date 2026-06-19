// Hooks do React.
// useEffect: executa carregamentos quando a tela abre ou filtros mudam.
// useMemo: evita recalcular filtro de risco sem necessidade.
// useState: cria estados da tela.
import { useEffect, useMemo, useState } from "react";

// Icones usados na interface.
import {
  Activity,
  ArrowDownToLine,
  FlaskConical,
  MapPin,
  Search,
  ShieldCheck,
  X
} from "lucide-react";

// Componentes de graficos da biblioteca Recharts.
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";


// URL base da API.
// Se existir VITE_API_URL no .env, usa ela.
// Senao, usa http://localhost:8010 como padrao.
const API = import.meta.env.VITE_API_URL || "http://localhost:8010";


// Tipo TypeScript que representa um municipio vindo da API.
type Municipality = {
  id_municipio: string;
  municipio: string;
  sigla_uf: string;
  regiao: string;
  ranking_2026: number;
  total_amostras_sisagua: number;
  ecoli_presente_pct: number | null;
  coliformes_presentes_pct: number | null;
  turbidez_acima_5_ut_pct: number | null;
  cloro_fora_0_2_a_5_mg_l_pct: number | null;
  atendimento_agua_pct: number;
  atendimento_esgoto_pct: number;
  tratamento_esgoto_pct: number;
  perdas_distribuicao_pct: number;
  indice_risco: number | null;
  nivel_risco: "Baixo" | "Atenção" | "Crítico" | "Sem dados";
};


// Tipo TypeScript que representa o resumo geral vindo da API.
type Summary = {
  municipios: number;
  municipios_com_sisagua: number;
  total_amostras: number;
  total_analises: number;
  ecoli_presente_pct_ponderado: number;
  atendimento_agua_medio_pct: number;
  regioes: Array<{
    regiao: string;
    amostras: number;
    ecoli_presente_pct_medio: number;
    atendimento_esgoto_pct_medio: number;
  }>;
};


// Cores usadas para cada nivel de risco.
// Isso centraliza a regra visual em um lugar so.
const riskColor: Record<Municipality["nivel_risco"], string> = {
  Baixo: "#4ade80",
  Atenção: "#fbbf24",
  Crítico: "#fb7185",
  "Sem dados": "#94a3b8"
};


// Links das fontes exibidos no rodape.
// Estes links sao informativos para o usuario final.
const sourceLinks = [
  [
    "SISAGUA",
    "https://dadosabertos.saude.gov.br/dataset/sisagua-vigilancia-parametros-basicos"
  ],
  [
    "Instituto Trata Brasil",
    "https://tratabrasil.org.br/ranking-do-saneamento-2026/"
  ],
  [
    "IBGE Localidades",
    "https://servicodados.ibge.gov.br/api/docs/localidades"
  ],
  [
    "IBGE SIDRA",
    "https://sidra.ibge.gov.br/tabela/4714"
  ]
];


// Formata numeros no padrao brasileiro.
// Se vier null ou undefined, mostra "—".
const fmt = (value: number | null | undefined, digits = 1) =>
  value == null
    ? "—"
    : value.toLocaleString("pt-BR", { maximumFractionDigits: digits });


// Componente principal da aplicacao.
function App() {
  // Guarda o resumo geral da API.
  const [summary, setSummary] = useState<Summary | null>(null);

  // Guarda a lista de municipios retornada pela API.
  const [municipalities, setMunicipalities] = useState<Municipality[]>([]);

  // Guarda as regioes retornadas pela API para preencher o select.
  const [regions, setRegions] = useState<string[]>([]);

  // Estado do filtro de regiao.
  const [region, setRegion] = useState("");

  // Estado do campo de busca por municipio.
  const [search, setSearch] = useState("");

  // Estado do filtro de risco.
  const [risk, setRisk] = useState("");

  // Municipio selecionado para abrir o modal de detalhes.
  const [selected, setSelected] = useState<Municipality | null>(null);

  // Estado de carregamento da tabela.
  const [loading, setLoading] = useState(true);

  // Mensagem de erro, caso a API falhe.
  const [error, setError] = useState("");


  // Carrega o resumo geral e a lista de regioes quando a tela abre.
  useEffect(() => {
    Promise.all([
      fetch(`${API}/api/resumo`).then((response) => {
        if (!response.ok) throw new Error("Erro ao carregar resumo");
        return response.json();
      }),
      fetch(`${API}/api/regioes`).then((response) => {
        if (!response.ok) throw new Error("Erro ao carregar regioes");
        return response.json();
      })
    ])
      .then(([summaryData, regionData]) => {
        setSummary(summaryData);
        setRegions(regionData.regioes);
      })
      .catch(() => setError("Não foi possível acessar a API."));
  }, []);


  // Atualiza a tabela quando o usuario filtra por regiao ou busca municipio.
  useEffect(() => {
    setLoading(true);

    // Monta os parametros da URL.
    const params = new URLSearchParams({ limite: "100" });

    if (region) params.set("regiao", region);
    if (search) params.set("busca", search);

    // Busca municipios na API.
    fetch(`${API}/api/municipios?${params}`)
      .then((response) => {
        if (!response.ok) throw new Error("API indisponível");
        return response.json();
      })
      .then((data) => {
        setMunicipalities(data.dados);
        setLoading(false);
      })
      .catch(() => {
        setError("Não foi possível carregar os municípios.");
        setLoading(false);
      });
  }, [region, search]);


  // Aplica o filtro de risco no front-end.
  // A API filtra regiao e busca; o risco e filtrado aqui na tela.
  const filtered = useMemo(
    () => municipalities.filter((item) => !risk || item.nivel_risco === risk),
    [municipalities, risk]
  );


  // Lista os 10 municipios com maior indice de risco/atencao.
  const attention = [...filtered]
    .filter((item) => item.indice_risco != null)
    .sort((a, b) => (b.indice_risco || 0) - (a.indice_risco || 0))
    .slice(0, 10);


  // Dados usados no grafico de dispersao.
  // Mantem apenas municipios com percentual de E. coli.
  const scatter = filtered.filter((item) => item.ecoli_presente_pct != null);


  // Faz download do CSV usando o endpoint da API.
  const exportCsv = () => {
    const params = new URLSearchParams();

    if (region) params.set("regiao", region);
    if (search) params.set("busca", search);

    window.location.href = `${API}/api/exportar.csv?${params}`;
  };


  // Renderizacao principal da tela.
  return (
    <div className="app-shell">
      <header className="project-header">
        <strong>Responsáveis do projeto:</strong>
        <span>Allan da Silva Pereira e Matheus Felipe Antunes Pereira</span>
      </header>

      <main>
        {/* Mostra erro caso alguma chamada da API falhe. */}
        {error && <div className="error-banner">{error}</div>}

        {/* Cards principais do dashboard. */}
        <section className="kpis">
          <Kpi
            icon={<MapPin />}
            label="Municípios analisados"
            value={fmt(summary?.municipios, 0)}
            note={`${summary?.municipios_com_sisagua || 0} com dados SISAGUA`}
          />

          <Kpi
            icon={<FlaskConical />}
            label="Amostras monitoradas"
            value={fmt(summary?.total_amostras, 0)}
            note={`${fmt(summary?.total_analises, 0)} análises realizadas`}
          />

          <Kpi
            icon={<Activity />}
            label="E. coli detectada"
            value={`${fmt(summary?.ecoli_presente_pct_ponderado, 2)}%`}
            note="percentual ponderado"
          />

          <Kpi
            icon={<ShieldCheck />}
            label="Atendimento de água"
            value={`${fmt(summary?.atendimento_agua_medio_pct, 1)}%`}
            note="média dos municípios"
          />
        </section>

        {/* Filtros da tela. */}
        <Filters
          regions={regions}
          region={region}
          risk={risk}
          search={search}
          setRegion={setRegion}
          setRisk={setRisk}
          setSearch={setSearch}
          exportCsv={exportCsv}
        />

        {/* Graficos principais. */}
        <section className="charts-grid">
          <AttentionChart data={attention} />
          <ScatterPanel data={scatter} />
        </section>

        {/* Painel com resumo regional. */}
        <RegionalPanel summary={summary} />

        {/* Tabela de municipios. */}
        <MunicipalityTable
          data={filtered}
          loading={loading}
          selectMunicipality={setSelected}
        />
      </main>

      {/* Modal de detalhes do municipio selecionado. */}
      {selected && <Detail item={selected} close={() => setSelected(null)} />}

      {/* Rodape com fontes. */}
      <Footer />
    </div>
  );
}


// Componente dos filtros da tela.
function Filters(props: {
  regions: string[];
  region: string;
  risk: string;
  search: string;
  setRegion: (value: string) => void;
  setRisk: (value: string) => void;
  setSearch: (value: string) => void;
  exportCsv: () => void;
}) {
  return (
    <section className="filters">
      {/* Campo de busca por municipio. */}
      <label className="search">
        <Search size={18} />
        <input
          aria-label="Buscar município"
          placeholder="Buscar município..."
          value={props.search}
          onChange={(event) => props.setSearch(event.target.value)}
        />
      </label>

      {/* Select de regiao. */}
      <select
        aria-label="Filtrar região"
        value={props.region}
        onChange={(event) => props.setRegion(event.target.value)}
      >
        <option value="">Todas as regiões</option>
        {props.regions.map((item) => (
          <option key={item}>{item}</option>
        ))}
      </select>

      {/* Select de nivel de risco. */}
      <select
        aria-label="Filtrar risco"
        value={props.risk}
        onChange={(event) => props.setRisk(event.target.value)}
      >
        <option value="">Todos os níveis</option>
        <option>Baixo</option>
        <option>Atenção</option>
        <option>Crítico</option>
        <option>Sem dados</option>
      </select>

      {/* Botao de exportacao CSV. */}
      <button onClick={props.exportCsv}>
        <ArrowDownToLine size={17} /> Exportar CSV
      </button>
    </section>
  );
}


// Grafico de barras com os municipios mais criticos.
function AttentionChart({ data }: { data: Municipality[] }) {
  return (
    <article className="panel wide">
      <PanelTitle
        title="Municípios por índice de atenção"
        subtitle="Indicador calculado com dados de qualidade da água e saneamento"
      />

      <ResponsiveContainer width="100%" height={300}>
        <BarChart
          data={data}
          layout="vertical"
          margin={{ left: 15, right: 20 }}
        >
          <CartesianGrid stroke="#dbe4ee" horizontal={false} />
          <XAxis type="number" domain={[0, 100]} stroke="#64748b" />

          <YAxis
            type="category"
            dataKey="municipio"
            width={105}
            stroke="#64748b"
            tick={{ fontSize: 11 }}
          />

          <Tooltip />

          <Bar dataKey="indice_risco" radius={[0, 8, 8, 0]}>
            {data.map((entry) => (
              <Cell
                key={entry.id_municipio}
                fill={riskColor[entry.nivel_risco]}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </article>
  );
}


// Grafico de dispersao comparando atendimento de esgoto com E. coli.
function ScatterPanel({ data }: { data: Municipality[] }) {
  return (
    <article className="panel">
      <PanelTitle
        title="Esgoto × E. coli"
        subtitle="Cada ponto representa um município"
      />

      <ResponsiveContainer width="100%" height={300}>
        <ScatterChart margin={{ left: 18, right: 14, bottom: 28 }}>
          <CartesianGrid stroke="#dbe4ee" />

          <XAxis
            type="number"
            dataKey="atendimento_esgoto_pct"
            name="Atendimento de esgoto"
            unit="%"
            stroke="#64748b"
            label={{
              value: "Eixo X: atendimento de esgoto (%)",
              position: "insideBottom",
              offset: -18
            }}
          />

          <YAxis
            type="number"
            dataKey="ecoli_presente_pct"
            name="E. coli"
            unit="%"
            stroke="#64748b"
            label={{
              value: "Eixo Y: E. coli detectada (%)",
              angle: -90,
              position: "insideLeft",
              offset: -8
            }}
          />

          <Tooltip cursor={{ strokeDasharray: "3 3" }} />

          <Scatter data={data} fill="#0369a1" />
        </ScatterChart>
      </ResponsiveContainer>
    </article>
  );
}


// Painel com leitura regional.
function RegionalPanel({ summary }: { summary: Summary | null }) {
  return (
    <section className="panel regional">
      <PanelTitle
        title="Leitura regional"
        subtitle="Médias e volume de amostras por região"
      />

      <div className="region-cards">
        {summary?.regioes.map((item) => (
          <div key={item.regiao}>
            <span>{item.regiao}</span>

            <strong>{fmt(item.ecoli_presente_pct_medio, 2)}%</strong>

            <small>
              E. coli média · {fmt(item.amostras, 0)} amostras
            </small>

            {/* Barra visual do atendimento de esgoto medio. */}
            <div className="meter">
              <i
                style={{
                  width: `${Math.min(item.atendimento_esgoto_pct_medio, 100)}%`
                }}
              />
            </div>

            <small>
              {fmt(item.atendimento_esgoto_pct_medio)}% atendimento de esgoto
            </small>
          </div>
        ))}
      </div>
    </section>
  );
}


// Tabela principal com os municipios.
function MunicipalityTable(props: {
  data: Municipality[];
  loading: boolean;
  selectMunicipality: (item: Municipality) => void;
}) {
  return (
    <section className="panel table-panel">
      <PanelTitle
        title="Explorador municipal"
        subtitle={`${props.data.length} municípios encontrados`}
      />

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Município</th>
              <th>Risco</th>
              <th>Amostras</th>
              <th>E. coli</th>
              <th>Esgoto</th>
              <th>Perdas</th>
              <th>Ranking</th>
            </tr>
          </thead>

          <tbody>
            {props.data.map((item) => (
              <tr
                key={item.id_municipio}
                onClick={() => props.selectMunicipality(item)}
              >
                <td>
                  <strong>{item.municipio}</strong>
                  <small>{item.sigla_uf} · {item.regiao}</small>
                </td>

                <td>
                  <span
                    className="risk"
                    style={{
                      color: riskColor[item.nivel_risco],
                      borderColor: riskColor[item.nivel_risco]
                    }}
                  >
                    {item.nivel_risco}
                  </span>
                </td>

                <td>{fmt(item.total_amostras_sisagua, 0)}</td>
                <td>{fmt(item.ecoli_presente_pct, 2)}%</td>
                <td>{fmt(item.atendimento_esgoto_pct)}%</td>
                <td>{fmt(item.perdas_distribuicao_pct)}%</td>
                <td>#{item.ranking_2026}</td>
              </tr>
            ))}
          </tbody>
        </table>

        {/* Mensagem enquanto carrega os dados. */}
        {props.loading && (
          <div className="loading">Consultando banco SQLite via API...</div>
        )}
      </div>
    </section>
  );
}


// Modal com detalhes de um municipio clicado na tabela.
function Detail({ item, close }: { item: Municipality; close: () => void }) {
  return (
    <div className="modal-backdrop" onClick={close}>
      <aside onClick={(event) => event.stopPropagation()}>
        <button className="close" onClick={close}>
          <X />
        </button>

        <span className="eyebrow">
          {item.regiao} · {item.sigla_uf}
        </span>

        <h2>{item.municipio}</h2>

        <div
          className="detail-risk"
          style={{ color: riskColor[item.nivel_risco] }}
        >
          {item.nivel_risco}
          <strong>{fmt(item.indice_risco)}</strong>
          <small>índice calculado de atenção</small>
        </div>

        <div className="details">
          <Metric
            label="Amostras SISAGUA"
            value={fmt(item.total_amostras_sisagua, 0)}
          />

          <Metric
            label="E. coli presente"
            value={`${fmt(item.ecoli_presente_pct, 2)}%`}
          />

          <Metric
            label="Coliformes presentes"
            value={`${fmt(item.coliformes_presentes_pct, 2)}%`}
          />

          <Metric
            label="Turbidez acima de 5 uT"
            value={`${fmt(item.turbidez_acima_5_ut_pct, 2)}%`}
          />

          <Metric
            label="Atendimento de água"
            value={`${fmt(item.atendimento_agua_pct)}%`}
          />

          <Metric
            label="Atendimento de esgoto"
            value={`${fmt(item.atendimento_esgoto_pct)}%`}
          />

          <Metric
            label="Tratamento de esgoto"
            value={`${fmt(item.tratamento_esgoto_pct)}%`}
          />

          <Metric
            label="Perdas na distribuição"
            value={`${fmt(item.perdas_distribuicao_pct)}%`}
          />
        </div>

        <p className="method-note">
          O índice é uma classificação exploratória para comparação entre municípios.
          Ele não substitui avaliação sanitária oficial.
        </p>
      </aside>
    </div>
  );
}


// Card de indicador do topo da tela.
function Kpi({
  icon,
  label,
  value,
  note
}: {
  icon: JSX.Element;
  label: string;
  value: string;
  note: string;
}) {
  return (
    <article className="kpi">
      <div className="kpi-icon">{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}


// Titulo padrao dos paineis.
function PanelTitle({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="panel-title">
      <div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
    </div>
  );
}


// Pequeno componente para mostrar uma metrica no modal.
function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}


// Rodape com links das fontes usadas no projeto.
function Footer() {
  return (
    <footer>
      Fontes dos dados:{" "}
      {sourceLinks.map(([label, href], index) => (
        <span key={href}>
          {index > 0 && " · "}
          <a href={href} target="_blank" rel="noreferrer">
            {label}
          </a>
        </span>
      ))}
    </footer>
  );
}


// Exporta o componente principal para ser usado pelo React/Vite.
export default App;