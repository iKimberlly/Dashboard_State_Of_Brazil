import re
import unicodedata
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="State of Data Brazil 2025 | DataHackers",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ============================================================
# IDENTIDADE VISUAL (PALETA OFICIAL DO PROJETO)
# ============================================================

GREEN = "#294F25"
GREEN_LIGHT = "#8EAD87"
DARK = "#18313B"
BLUE = "#4386A5"
CYAN = "#79CFF2"
GRAY_BORDER = "#E5EAE6"
BG_SOFT = "#F6F9F7"

PALETTE_YEARS = {
    "2022": CYAN,
    "2023": BLUE,
    "2024": DARK,
}

PALETTE_WORK_MODEL = {
    "100% Remoto": GREEN,
    "Híbrido Flexível": BLUE,
    "Híbrido Fixo": CYAN,
    "100% Presencial": DARK,
}

WORK_MODEL_ORDER = [
    "100% Remoto",
    "Híbrido Flexível",
    "Híbrido Fixo",
    "100% Presencial",
]

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

FILE_CANDIDATES = [
    BASE_DIR / "Limpado.xlsx",
    BASE_DIR / "Limpado(2).xlsx",
    DATA_DIR / "Limpado.xlsx",
    DATA_DIR / "bases_state_of_data.xlsx",
    BASE_DIR / "bases_state_of_data.xlsx",
]

FILE = next((path for path in FILE_CANDIDATES if path.exists()), FILE_CANDIDATES[0])

LOGO_CANDIDATES = [
    BASE_DIR / "Logo DataHackers em PNG.png",
    DATA_DIR / "Logo DataHackers em PNG.png",
    BASE_DIR / "datahackers_state_of_data_brazil_2025.png",
    BASE_DIR / "datahackers_state_of_data_brazil_2025.webp",
    DATA_DIR / "datahackers_state_of_data_brazil_2025.png",
]
LOGO_PATH = next((path for path in LOGO_CANDIDATES if path.exists()), None)

# ============================================================
# MAPEAMENTO DE COLUNAS ENTRE AS EDIÇÕES (2022, 2023 E 2024)
# ============================================================

ALIASES = {
    "idade": ["Idade", "1.a_idade"],
    "faixa_idade": ["Faixa idade", "1.a.1_faixa_idade"],
    "genero": ["Genero", "1.b_genero"],
    "regiao": ["Regiao onde mora", "1.i.2_regiao_onde_mora"],
    "uf": ["uf onde mora", "1.i.1_uf_onde_mora"],
    "estado": ["Estado onde mora", "1.i_estado_onde_mora"],
    "escolaridade": ["Nivel de Ensino", "1.l_nivel_de_ensino"],
    "area_formacao": ["Área de Formação", "1.m_área_de_formação"],
    "situacao_trabalho": [
        "Qual sua situação atual de trabalho?",
        "2.a_situação_de_trabalho",
    ],
    "cargo": ["Cargo Atual", "2.f_cargo_atual"],
    "senioridade": ["Nivel", "2.g_nivel"],
    "salario": ["Faixa salarial", "2.h_faixa_salarial"],
    "experiencia_dados": [
        "Quanto tempo de experiência na área de dados você tem?",
        "2.i_tempo_de_experiencia_em_dados",
    ],
    "satisfacao": [
        "Você está satisfeito na sua empresa atual?",
        "2.k_satisfeito_atualmente",
    ],
    "motivo_insatisfacao": [
        "Qual o principal motivo da sua insatisfação com a empresa atual?",
        "2.l_motivo_insatisfacao",
    ],
    "intencao_mudanca": [
        "Você pretende mudar de emprego nos próximos 6 meses?",
        "2.n_planos_de_mudar_de_emprego_6m",
    ],
    "modelo_atual": [
        "Atualmente qual a sua forma de trabalho?",
        "2.r_modelo_de_trabalho_atual",
    ],
    "modelo_ideal": [
        "Qual a forma de trabalho ideal para você?",
        "2.s_modelo_de_trabalho_ideal",
    ],
}

SHEET_NAMES = {
    "2022": ["State_of_data_2022 - Transforma", "State_of_data_2022"],
    "2023": ["State_of_data_BR_2023 - Transfo", "State_of_data_BR_2023_Kaggle - "],
    "2024": ["State of Data 2024 - Transforma", "Final Dataset - State of Data 2"],
}


# ============================================================
# FUNÇÕES DE PADRONIZAÇÃO E LIMPEZA
# ============================================================


def header_name(col):
    value = str(col).strip()
    match = re.match(
        r"^\(?\s*['\"]?([^,]+)['\"]?\s*,\s*['\"]?(.*?)['\"]?\s*\)?$",
        value,
    )
    return match.group(2).strip() if match else value


def norm(value):
    value = unicodedata.normalize("NFKD", str(value).strip().lower())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", value)


def clean(series):
    return (
        series.astype("string")
        .str.strip()
        .replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA, "NaT": pd.NA})
    )


def region_name(value):
    if pd.isna(value):
        return None
    return {
        "norte": "Norte",
        "nordeste": "Nordeste",
        "centrooeste": "Centro-oeste",
        "sudeste": "Sudeste",
        "sul": "Sul",
    }.get(norm(value))


def gender_name(value):
    if pd.isna(value):
        return None
    value_norm = norm(value)
    if "mascul" in value_norm:
        return "Masculino"
    if "feminin" in value_norm:
        return "Feminino"
    return "Outros / Não identificado"


def yes_no(value):
    if pd.isna(value):
        return None
    value_norm = norm(value)
    if value_norm in {"1", "10", "sim", "yes", "true"} or value_norm.startswith("sim"):
        return "Sim"
    if value_norm in {"0", "00", "nao", "no", "false"} or value_norm.startswith("nao"):
        return "Não"
    return None


def standardize_work_model(value):
    if pd.isna(value):
        return None
    v = norm(value)
    if "100remoto" in v:
        return "100% Remoto"
    if "hibridoflexivel" in v:
        return "Híbrido Flexível"
    if "hibridocomdiasfixos" in v or "hibridofixo" in v:
        return "Híbrido Fixo"
    if "100presencial" in v:
        return "100% Presencial"
    return None


def standardize_work_situation(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    v = norm(text)
    if "clt" in v:
        return "Empregado (CLT)"
    if "cnpj" in v or "empreendedor" in v:
        return "Empreendedor / PJ (CNPJ)"
    if "estagiario" in v:
        return "Estagiário"
    if "servidorpublico" in v:
        return "Servidor Público"
    if "academico" in v or "pesquisador" in v:
        return "Acadêmico / Pesquisador"
    if "estudante" in v:
        return "Estudante"
    if "desempregado" in v or "buscandoemprego" in v:
        return "Sem vínculo / Buscando"
    return text


def standardize_role(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    v = norm(text)
    if "arquitetodedados" in v or "dataarchitect" in v:
        return "Arquiteto de Dados"
    if "machinelearning" in v or "mlengineer" in v or "aiengineer" in v:
        return "Engenheiro de ML / IA"
    if "engenheirodedados" in v or "dataengineer" in v:
        return "Engenheiro de Dados"
    if "cientistadedados" in v or "datascientist" in v:
        return "Cientista de Dados"
    if "analyticsengineer" in v:
        return "Analytics Engineer"
    if "productmanager" in v or "productowner" in v or "dataproduct" in v:
        return "Data Product Manager / PO"
    if "analistadedados" in v or "dataanalyst" in v:
        return "Analista de Dados"
    if "analistadebi" in v or "bianalyst" in v:
        return "Analista de BI"
    if "analistadenegocios" in v or "businessanalyst" in v:
        return "Analista de Negócios"
    if "desenvolvedor" in v or "engenheirodesoftware" in v or "analistadesistemas" in v:
        return "Eng. de Software / Dev"
    if "estatistico" in v:
        return "Estatístico"
    if "professor" in v or "pesquisador" in v:
        return "Professor / Pesquisador"
    if "suporte" in v or "analistatecnico" in v:
        return "Analista de Suporte / Técnico"
    return text


def standardize_dissatisfaction_reason(raw_reason):
    if not raw_reason:
        return None
    txt = str(raw_reason).strip()
    v = norm(txt)
    if not v or v in {"nan", "none", "na"}:
        return None
    if "remuneracao" in v or "salario" in v:
        return "Salário/remuneração não corresponde à realidade do mercado"
    if "crescimento" in v or "oportunidade" in v:
        return "Falta de oportunidade de crescimento no emprego atual"
    if "maturidadeanalitica" in v:
        return "Falta de maturidade analítica na empresa"
    if "aprender" in v or "referencias" in v:
        return "Gostaria de aprender mais e trabalhar com referências na área"
    if "beneficios" in v:
        return "Benefícios insuficientes"
    if "flexibilidade" in v or "remoto" in v:
        return "Não há flexibilidade de trabalho remoto"
    if "outraarea" in v or "outraareadeatuacao" in v:
        return "Gostaria de trabalhar em outra área de atuação"
    if "clima" in v or "ambientedetrabalho" in v or "ambiente" in v:
        return "O clima/ambiente de trabalho não é bom"
    if "proposito" in v:
        return "Não acredito no propósito do trabalho e da empresa"
    if "lider" in v or "gestor" in v:
        return "Problemas na relação com a liderança"
    return txt


def extract_dissatisfaction_reasons(series):
    reasons = []
    for val in clean(series).dropna():
        for part in str(val).split(","):
            mapped = standardize_dissatisfaction_reason(part)
            if mapped:
                reasons.append(mapped)
    return reasons


def extract_dissatisfaction_by_year(df):
    """
    Conta pessoas que citaram cada motivo por edição.
    A pergunta permite múltiplas respostas; por isso cada percentual é
    calculado sobre pessoas que informaram pelo menos um motivo.
    """
    rows = []
    sub = df[["ano", "motivo_insatisfacao"]].copy()
    sub["motivo_clean"] = clean(sub["motivo_insatisfacao"])
    sub = sub.dropna(subset=["motivo_clean"])

    for respondent_id, (_, row) in enumerate(sub.iterrows()):
        motivos_pessoa = set()
        for part in str(row["motivo_clean"]).split(","):
            mapped = standardize_dissatisfaction_reason(part)
            if mapped:
                motivos_pessoa.add(mapped)
        for motivo in motivos_pessoa:
            rows.append({
                "ano": str(row["ano"]),
                "respondente": respondent_id,
                "Motivo": motivo,
            })

    if not rows:
        return pd.DataFrame(
            columns=["ano", "Motivo", "Respondentes", "Base de respondentes", "Participação (%)"]
        )

    res = pd.DataFrame(rows)
    counts = (
        res.groupby(["ano", "Motivo"])["respondente"]
        .nunique()
        .reset_index(name="Respondentes")
    )
    denominadores = res.groupby("ano")["respondente"].nunique().rename("Base de respondentes")
    counts = counts.join(denominadores, on="ano")
    counts["Participação (%)"] = counts["Respondentes"] / counts["Base de respondentes"] * 100
    return counts


def simplify_intention(value):
    if pd.isna(value):
        return None
    v = norm(value)
    if "naoestoubuscandoenaopretendo" in v:
        return "Não pretende mudar"
    if "abertoaoutrasoportunidades" in v:
        return "Aberto a oportunidades"
    if "estouembusca" in v:
        return "Buscando ativamente"
    return str(value).strip()


def salary_order(values):
    def sort_key(value):
        label = norm(value)
        amounts = re.findall(r"\d[\d.]*", str(value))
        if label.startswith("acima") or "maisde" in label:
            return (1, 0)
        if label.startswith("menos") or label.startswith("abaixo"):
            return (0, 0)
        amount = int(amounts[0].replace(".", "")) if amounts else 0
        return (0, amount)

    return sorted(values, key=sort_key)


def estimate_salary_midpoint(faixa):
    if pd.isna(faixa):
        return None
    texto = str(faixa)
    numeros = re.findall(r"\d[\d.]*", texto)
    valores = [int(n.replace(".", "")) for n in numeros]
    texto_norm = norm(texto)
    if not valores:
        return None
    if texto_norm.startswith(("menos", "abaixo")):
        return 800.0
    if texto_norm.startswith("acima") or "maisde" in texto_norm:
        return valores[0] * 1.15
    if len(valores) >= 2:
        return (valores[0] + valores[1]) / 2.0
    return float(valores[0])


def format_brl(value):
    if value is None or pd.isna(value):
        return "—"
    return f"R$ {value:,.0f}".replace(",", ".")


# ============================================================
# CARREGAMENTO DAS BASES
# ============================================================


@st.cache_data(show_spinner="Carregando bases State of Data (2022, 2023 e 2024)...")
def load_data(file_path, file_mtime):
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {path}. Coloque o arquivo 'Limpado.xlsx' na mesma pasta do script."
        )

    book = pd.ExcelFile(path)
    bases = {}

    for year, possible_names in SHEET_NAMES.items():
        sheet = next((name for name in possible_names if name in book.sheet_names), None)
        if sheet is None:
            sheet = next((name for name in book.sheet_names if year in name), None)
        if sheet is None:
            continue

        raw = pd.read_excel(path, sheet_name=sheet)
        if raw.empty:
            continue

        raw.columns = [header_name(col) for col in raw.columns]
        lookup = {norm(col): col for col in raw.columns}
        out = pd.DataFrame(index=raw.index)

        for field, aliases in ALIASES.items():
            found = next(
                (lookup[norm(alias)] for alias in aliases if norm(alias) in lookup),
                None,
            )
            if found is None:
                for alias in aliases:
                    key = norm(alias)
                    found = next(
                        (
                            original
                            for normalized, original in lookup.items()
                            if len(key) > 12 and (key in normalized or normalized in key)
                        ),
                        None,
                    )
                    if found:
                        break
            out[field] = raw[found] if found else pd.NA

        out["ano"] = year
        out["Região"] = out["regiao"].apply(region_name)
        out["UF"] = clean(out["uf"]).str.upper()
        out["Gênero"] = out["genero"].apply(gender_name)
        out["Satisfação"] = out["satisfacao"].apply(yes_no)
        out["Modelo Atual"] = out["modelo_atual"].apply(standardize_work_model)
        out["Modelo Ideal"] = out["modelo_ideal"].apply(standardize_work_model)
        out["Situação Trabalho"] = out["situacao_trabalho"].apply(standardize_work_situation)
        out["Intenção"] = out["intencao_mudanca"].apply(simplify_intention)
        out["Salário Estimado"] = out["salario"].apply(estimate_salary_midpoint)
        out["Cargo Padronizado"] = out["cargo"].apply(standardize_role)
        bases[year] = out

    if not bases:
        raise ValueError(
            f"Não encontrei abas válidas de 2022, 2023 ou 2024. Abas disponíveis: {', '.join(book.sheet_names)}"
        )

    return bases


# ============================================================
# COMPONENTES VISUAIS (KPIs E ESTILO PADRÃO DOS GRÁFICOS)
# ============================================================


def render_kpis(items):
    """Mostra indicadores em caixas recolhidas, abertas sob demanda."""
    cols = st.columns(len(items), gap="small")
    for col, (label, value, detail) in zip(cols, items):
        with col:
            with st.popover(f" {label}", use_container_width=True):
                st.metric(label=label, value=value)
                st.write(detail)
                st.caption(
                    "Valor calculado com os registros que permanecem "
                    "após a aplicação dos filtros do painel."
                )


def style_fig(
    fig, height=270, top=24, bottom=28, left=54, right=22, font_size=12
):
    """Estilo responsivo com tipografia configurável por gráfico."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        autosize=True,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", color="#18313B", size=font_size),
        title=dict(font=dict(size=font_size + 3, color="#18313B"), x=0.01, xanchor="left"),
        margin=dict(l=left, r=right, t=top, b=bottom),
        hoverlabel=dict(bgcolor="white", font_size=font_size, font_color="#18313B"),
        legend=dict(
            font=dict(size=max(font_size - 1, 10), color="#18313B"),
            title_font=dict(size=max(font_size - 1, 10), color="#18313B"),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#E8EFE9",
        zerolinecolor="#C9D3CB",
        tickfont=dict(size=font_size, color="#18313B"),
        title_font=dict(size=font_size, color="#18313B"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#E8EFE9",
        zerolinecolor="#C9D3CB",
        tickfont=dict(size=font_size, color="#18313B"),
        title_font=dict(size=font_size, color="#18313B"),
    )
    return fig


# ============================================================
# MAPA DO BRASIL (COM FALLBACK OFFLINE)
# ============================================================


@st.cache_data(show_spinner=False)
def load_brazil_geojson():
    url = (
        "https://raw.githubusercontent.com/codeforgermany/"
        "click_that_hood/main/public/data/brazil-states.geojson"
    )
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    geojson = response.json()
    for feature in geojson.get("features", []):
        props = feature.get("properties", {})
        sigla = (
            props.get("sigla")
            or props.get("SIGLA_UF")
            or props.get("abbrev")
            or props.get("postal")
            or ""
        )
        props["UF"] = str(sigla).upper()
    return geojson


def show_chart_info(fig=None, source="Pesquisas State of Data Brasil 2022, 2023 e 2024", title=None, description=None):
    """Mostra um ícone de ajuda alinhado ao título e uma explicação específica do gráfico."""
    try:
        chart_title = title or (fig.layout.title.text if fig is not None else None) or "Visualização de dados"
    except Exception:
        chart_title = title or "Visualização de dados"

    if fig is not None:
        try:
            fig.update_layout(title=None)
        except Exception:
            pass

    explanations = [
        (("Respondentes por Ano e Senioridade", "Respondentes por ano e senioridade"),
         "O gráfico compara o número de respondentes por nível de senioridade em cada edição da pesquisa. Cada coluna corresponde a um ano; os segmentos coloridos representam Júnior, Pleno, Sênior e participantes sem nível informado. A altura total da coluna é o total de respondentes classificados por senioridade naquele ano. Use os números dentro dos segmentos para comparar as quantidades, e não como percentuais."),
        (("Pirâmide Etária por Gênero", "Pirâmide por gênero"),
         "A pirâmide mostra como os participantes se distribuem pelas faixas etárias, separando as respostas por gênero. As barras à esquerda representam Masculino e as barras à direita, Feminino. Quanto maior a barra, maior o número de participantes naquela combinação de faixa etária e gênero. A visualização permite identificar as faixas etárias mais representadas e diferenças na composição dos grupos; não representa a população brasileira inteira, mas os respondentes da pesquisa."),
        (("Escolaridade por Ano", "Formação acadêmica", "Escolaridade por ano"),
         "Compara a distribuição da formação acadêmica dos respondentes entre 2022, 2023 e 2024. Cada categoria no eixo vertical é um nível de escolaridade; as barras coloridas representam os anos e seu comprimento indica a participação percentual naquele ano. Percentuais maiores indicam que aquele nível de formação aparece com maior frequência entre os respondentes da edição. As proporções são calculadas sobre as respostas válidas de escolaridade de cada ano."),
        (("Distribuição salarial em", "Faixas Salariais por Ano", "Distribuição das faixas salariais"),
         "Mostra como os respondentes se distribuem entre as faixas de remuneração em cada edição. Cada faixa é uma categoria de salário declarada no questionário; portanto, não equivale a um salário individual exato. A participação percentual permite comparar o peso de cada intervalo dentro do conjunto de respostas salariais válidas do ano. Observe quais faixas concentram mais participantes e como essa composição muda entre as edições."),
        (("Variação por Faixa", "Variação salarial"),
         "Compara a participação de cada faixa salarial entre os anos selecionados. A diferença é apresentada em pontos percentuais (p.p.): valores positivos indicam que a faixa passou a representar uma parcela maior dos respondentes; valores negativos indicam redução. Isso mostra mudança na composição das respostas, não necessariamente aumento ou queda do salário de uma mesma pessoa."),
        (("Mediana Salarial por Situação de Trabalho", "Remoto ou presencial", "Quem recebe mais"),
         "Compara a mediana salarial estimada para cada modalidade de trabalho ao longo dos anos. As linhas representam as modalidades (remoto, híbrido e presencial), e cada ponto corresponde à mediana estimada naquela edição. A mediana divide a distribuição em duas metades: aproximadamente metade dos respondentes está em faixas abaixo dela e metade em faixas acima. Como o questionário registra intervalos salariais, os valores são estimativas, não salários exatos."),
        (("Mediana Salarial Estimada por Cargo", "Remuneração por cargo", "Salários medianos por cargo"),
         "Compara a mediana salarial estimada entre os cargos informados pelos participantes. Cada linha/ponto corresponde a um cargo e sua posição no eixo horizontal indica a faixa mediana estimada. Cargos mais à direita apresentam uma mediana estimada maior dentro dos dados filtrados. A estimativa é derivada das faixas salariais categóricas da pesquisa; não deve ser interpretada como salário exato nem como comparação causal entre profissões."),
        (("Modelos de Trabalho por Ano",),
         "Compara a composição dos modelos de trabalho em cada edição: remoto, híbrido flexível, híbrido fixo e presencial. Cada coluna representa um ano e totaliza 100%; os segmentos mostram a participação percentual de cada modalidade entre as respostas válidas. Assim, é possível observar quais modelos são mais comuns e se sua participação aumentou ou diminuiu ao longo do período."),
        (("Satisfação por Modelo de Trabalho",),
         "Mostra, para cada modalidade de trabalho, a proporção de respondentes que se declararam satisfeitos ou não satisfeitos. Cada barra corresponde a um modelo e soma 100%. Compare o tamanho dos segmentos para verificar em quais modalidades a parcela de satisfeitos é maior ou menor. O resultado descreve a percepção dos participantes da pesquisa e não demonstra, por si só, que o modelo de trabalho causa maior satisfação."),
        (("Motivos de insatisfação", "Motivos de Insatisfação"),
         "Apresenta os motivos de insatisfação mais citados e permite acompanhar sua participação nos anos selecionados. Cada barra representa um motivo; o comprimento indica o percentual de respondentes que o mencionou naquele ano, e o controle temporal permite alternar entre as edições. Os motivos são respostas de múltipla seleção: uma pessoa podia indicar mais de um, portanto os percentuais não precisam somar 100%. Uma mudança na posição ou no comprimento das barras indica alteração na frequência relativa das menções."),
        (("Distribuição geográfica", "Distribuição Geográfica", "por estado", "por UF"),
         "O mapa coroplético apresenta a distribuição dos participantes por Unidade da Federação (UF). Cada estado é colorido conforme sua participação percentual no total de respondentes com UF identificada dentro dos filtros ativos: tons mais escuros indicam maior concentração relativa e tons mais claros, menor participação. Ao passar o mouse sobre uma UF, consulte a quantidade de participantes e seu percentual. A comparação é feita entre os respondentes da pesquisa — não representa a distribuição da população brasileira. Ao clicar em um estado, o painel aplica essa UF aos demais gráficos."),
    ]

    if description is None:
        title_lower = str(chart_title).lower()
        description = next(
            (explanation for fragments, explanation in explanations
             if any(fragment.lower() in title_lower for fragment in fragments)),
            "Este gráfico resume as respostas da variável indicada no título para os anos e filtros selecionados. Leia os eixos e a legenda para identificar a categoria, o período e a unidade apresentada. Passe o mouse sobre barras, linhas, pontos ou áreas para consultar os valores detalhados. Os resultados descrevem os participantes que responderam à pergunta e possuem dados válidos para essa variável.",
        )

    info_col, title_col = st.columns([0.045, 0.955], vertical_alignment="center", gap="small")
    with info_col:
        with st.popover("", help="Explicação deste gráfico"):
            st.markdown(f"**{chart_title}**")
            st.write(description)
            st.caption(
                f"Fonte: {source}. A análise considera os anos, região e estado selecionados. "
                "Os resultados descrevem os respondentes com informação válida para a variável."
            )
    with title_col:
        st.markdown(f"**{chart_title}**")


def render_state_map(df, height=345):
    d = df[df["UF"].str.fullmatch(r"[A-Z]{2}", na=False)].copy()
    if d.empty:
        st.info("Sem UFs identificadas para os filtros selecionados.")
        return

    tab = d.groupby("UF").size().rename("Participantes").reset_index()
    tab["Participação (%)"] = tab["Participantes"] / tab["Participantes"].sum() * 100

    try:
        geojson = load_brazil_geojson()
        fig = px.choropleth(
            tab,
            geojson=geojson,
            locations="UF",
            featureidkey="properties.UF",
            color="Participação (%)",
            hover_name="UF",
            hover_data={"Participantes": ":,", "Participação (%)": ":.1f", "UF": False},
            color_continuous_scale=[
                [0.0, "#DFF4FC"],
                [0.35, CYAN],
                [0.7, BLUE],
                [1.0, DARK],
            ],
        )
        fig.update_geos(
            fitbounds="locations",
            visible=False,
            showland=True,
            landcolor=BG_SOFT,
        )
        fig.update_layout(
            height=height,
            margin=dict(l=0, r=0, t=8, b=4),
            paper_bgcolor="white",
            font=dict(family="Arial, sans-serif", color="#18313B", size=13),
            coloraxis_colorbar=dict(
                title=dict(text="%", font=dict(size=13)),
                tickfont=dict(size=12),
                ticksuffix="%",
                thickness=14,
                len=0.82,
            ),
        )
        st.caption("Clique em um estado no mapa para aplicar essa UF aos filtros do painel.")
        try:
            map_event = st.plotly_chart(
                fig,
                use_container_width=True,
                config={"displayModeBar": False},
                key="mapa_interativo_uf",
                on_select="rerun",
                selection_mode="points",
            )
            selected_points = getattr(getattr(map_event, "selection", None), "points", []) or []
            if selected_points:
                clicked_uf = selected_points[0].get("location")
                if clicked_uf and clicked_uf in tab["UF"].values:
                    st.session_state["_uf_pendente_mapa"] = clicked_uf
                    st.rerun()
        except TypeError:
            st.plotly_chart(
                fig, use_container_width=True, config={"displayModeBar": False})
    except Exception:
        top_uf = tab.sort_values("Participantes", ascending=True).tail(10)
        fig = px.bar(
            top_uf,
            x="Participantes",
            y="UF",
            orientation="h",
            text="Participação (%)",
            color_discrete_sequence=[BLUE],
        )
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", textfont_size=12)
        style_fig(fig, height=height, top=18, bottom=28, left=34, right=48)
        show_chart_info(fig)
        st.plotly_chart(
            fig, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# CSS CUSTOMIZADO (TOPO, KPIs E APROVEITAMENTO DE TELA)
# ============================================================

st.markdown(
    """
    <style>
    :root {
        --green: #294F25;
        --green-light: #8EAD87;
        --dark: #18313B;
        --blue: #4386A5;
        --cyan: #79CFF2;
        --gray-border: #E5EAE6;
        --bg-soft: #F6F9F7;
    }

    #MainMenu, footer, header {
        visibility: hidden;
    }
    section[data-testid="stSidebar"] {
        display: none;
    }
    .block-container {
        padding: 0.35rem clamp(0.55rem, 1.2vw, 1.1rem) 0.45rem;
        max-width: 100%;
        background-color: #FFFFFF;
    }

    /* Os gráficos acompanham a largura real da coluna em desktop, tablet e celular. */
    div[data-testid="stPlotlyChart"] {
        width: 100% !important;
        max-width: 100% !important;
        margin-top: -7px !important;
        margin-bottom: 0 !important;
    }
    div[data-testid="stPlotlyChart"] > div {
        width: 100% !important;
    }
    div[data-testid="stHorizontalBlock"] {
        gap: 0.65rem !important;
    }
    div[data-testid="stVerticalBlock"] {
        gap: 0.45rem !important;
    }

    [data-testid="stImage"] {
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        height: 58px !important;
        max-height: 58px !important;
        background: transparent !important;
        padding: 0 !important;
        margin: 0 !important;
    }
    [data-testid="stImage"] img {
        max-height: 52px !important;
        width: auto !important;
        max-width: 100% !important;
        object-fit: contain !important;
    }

    .top-header-title {
        height: 58px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: clamp(16px, 1.3vw, 21px);
        font-weight: 700;
        color: var(--dark);
        text-align: center;
        line-height: 1.2;
        padding: 0 8px;
    }

    /* Navegação na barra superior */
    div[data-testid="stRadio"] {
        height: 58px !important;
        min-height: 58px !important;
        max-height: 58px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-end !important;
        margin: 0 !important;
    }
    div[data-testid="stRadio"] > div {
        height: 58px;
        display: flex;
        align-items: center;
        justify-content: flex-end;
    }
    div[data-testid="stRadio"] [role="radiogroup"] {
        display: flex !important;
        flex-direction: row !important;
        align-items: center !important;
        justify-content: flex-end !important;
        gap: 8px !important;
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label {
        padding: 12px 18px !important;
        margin: 0 !important;
        background: #F6F9F7 !important;
        color: #3D4852 !important;
        cursor: pointer !important;
        white-space: nowrap !important;
        border: 1px solid #E5EAE6 !important;
        border-bottom: 3px solid transparent !important;
        border-radius: 9px 9px 0 0 !important;
        min-width: 112px !important;
        justify-content: center !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label > div:first-child,
    div[data-testid="stRadio"] [role="radiogroup"] > label > span:first-child:not(:last-child),
    div[data-testid="stRadio"] [role="radiogroup"] > label input[type="radio"] {
        display: none !important;
        width: 0 !important;
        height: 0 !important;
        position: absolute !important;
        opacity: 0 !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label:has(input:checked) {
        color: var(--dark) !important;
        background: #EAF4F8 !important;
        border: 1px solid #C8DFE9 !important;
        border-bottom: 4px solid var(--blue) !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label:hover {
        color: var(--blue) !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label p,
    div[data-testid="stRadio"] [role="radiogroup"] > label span {
        font-size: 17px !important;
        font-weight: 700 !important;
        margin: 0 !important;
        color: inherit !important;
    }

    @media (max-width: 900px) {
        div[data-testid="stRadio"] [role="radiogroup"] { gap: 4px !important; }
        div[data-testid="stRadio"] [role="radiogroup"] > label { min-width: 0 !important; padding: 9px 10px !important; }
        div[data-testid="stRadio"] [role="radiogroup"] > label p,
        div[data-testid="stRadio"] [role="radiogroup"] > label span { font-size: 14px !important; }
    }

    div[data-testid="stSelectbox"] label,
    div[data-testid="stMultiSelect"] label {
        font-weight: 700 !important;
        color: var(--dark) !important;
        font-size: 11.5px !important;
        margin-bottom: 2px !important;
    }

    .kpi-card {
        background: var(--bg-soft);
        border: 1px solid var(--gray-border);
        border-left: 4px solid var(--blue);
        border-radius: 8px;
        padding: 8px 12px;
        margin: 4px 0 8px 0;
    }
    .kpi-label {
        font-size: 11.5px;
        font-weight: 700;
        color: #4A5A63;
        text-transform: uppercase;
        letter-spacing: 0.3px;
    }
    .kpi-value {
        font-size: 20px;
        font-weight: 800;
        color: var(--dark);
        line-height: 1.2;
        margin: 2px 0;
    }
    .kpi-sub {
        font-size: 12px;
        color: #4A5A63;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .chart-subtitle {
        font-size: 16px;
        font-weight: 700;
        color: var(--dark);
        margin: 4px 0 2px 4px;
    }


    /* Notebook/tablet: reduzir tipografia e respiros sem cortar os gráficos. */
    @media (max-width: 1100px) {
        .block-container {
            padding-left: 0.7rem;
            padding-right: 0.7rem;
        }
        .top-header-title {
            font-size: 15px;
        }
        div[data-testid="stRadio"] [role="radiogroup"] > label {
            padding: 8px 10px !important;
            min-width: 0 !important;
        }
    }

    /* Celular: cabeçalho e controles podem quebrar linha; gráficos ficam em coluna. */
    @media (max-width: 700px) {
        .block-container {
            padding: 0.35rem 0.55rem 0.6rem;
        }
        .top-header-title {
            height: auto;
            min-height: 42px;
            justify-content: flex-start;
            text-align: left;
            font-size: 14px;
            padding: 4px 0;
        }
        [data-testid="stImage"] {
            height: 42px !important;
            max-height: 42px !important;
        }
        [data-testid="stImage"] img {
            max-height: 38px !important;
        }
        div[data-testid="stRadio"] {
            height: auto !important;
            min-height: 42px !important;
            max-height: none !important;
            justify-content: flex-start !important;
        }
        div[data-testid="stRadio"] > div {
            height: auto !important;
            justify-content: flex-start !important;
        }
        div[data-testid="stRadio"] [role="radiogroup"] {
            flex-wrap: wrap !important;
            justify-content: flex-start !important;
            gap: 4px !important;
        }
        div[data-testid="stRadio"] [role="radiogroup"] > label {
            padding: 7px 9px !important;
            border-radius: 7px !important;
        }
        div[data-testid="stRadio"] [role="radiogroup"] > label p,
        div[data-testid="stRadio"] [role="radiogroup"] > label span {
            font-size: 13px !important;
        }
        div[data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            gap: 0.35rem !important;
        }
        div[data-testid="stPlotlyChart"] {
            margin-top: -4px !important;
        }
        .chart-subtitle {
            font-size: 14px;
        }
    }

        /* Navegação em abas de site: botões retangulares, sem círculos de radio */
        div[data-testid="stButton"] > button {
            min-height: 42px !important;
            border-radius: 8px 8px 0 0 !important;
            border: 0 !important;
            border-bottom: 3px solid transparent !important;
            background: transparent !important;
            color: #18313B !important;
            font-size: 15px !important;
            font-weight: 600 !important;
            padding: 8px 12px !important;
            white-space: nowrap !important;
            box-shadow: none !important;
        }
        div[data-testid="stButton"] > button:hover {
            background: #EEF5F7 !important;
            color: #18313B !important;
            border-bottom-color: #79CFF2 !important;
        }
        div[data-testid="stButton"] > button[kind="primary"] {
            background: #EEF5F7 !important;
            color: #18313B !important;
            border-bottom: 3px solid #4386A5 !important;
        }
        div[data-testid="stButton"] > button[kind="secondary"] {
            background: transparent !important;
            color: #18313B !important;
            border-bottom: 3px solid transparent !important;
        }
        @media (max-width: 900px) {
            div[data-testid="stButton"] > button {
                font-size: 13px !important;
                padding: 7px 5px !important;
                min-height: 40px !important;
            }
        }
        @media (max-width: 600px) {
            div[data-testid="stButton"] > button {
                font-size: 11px !important;
                white-space: normal !important;
                line-height: 1.15 !important;
                min-height: 48px !important;
            }
        }

    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
def reset_filters_on_page_change():
    """Restaura os filtros padrão sempre que o usuário troca de aba."""
    for key in [
        "filtro_anos",
        "filtro_regiao",
        "filtro_estados",
        "filtro_senioridade",
    ]:
        st.session_state.pop(key, None)


# CABEÇALHO SUPERIOR (LOGO + TÍTULO CENTRAL + ABAS)
# ============================================================

logo_col, title_col, nav_col = st.columns([0.20, 0.48, 0.32], gap="small", vertical_alignment="center")

with logo_col:
    if LOGO_PATH and LOGO_PATH.exists():
        st.image(str(LOGO_PATH))
    else:
        st.markdown(
            f"<div style='height:58px;display:flex;align-items:center;font-size:17px;font-weight:700;color:{DARK};'>DataHackers | State of Data</div>",
            unsafe_allow_html=True,
        )

with title_col:
    st.markdown(
        '<div class="top-header-title">Panorama sobre o mercado de trabalho brasileiro na área de dados/TI</div>',
        unsafe_allow_html=True,
    )

def set_dashboard_page(page):
    """Atualiza a aba ativa e limpa os filtros ao navegar entre seções."""
    atual = st.session_state.get("pagina_dashboard", "🏠 Home")
    if atual != page:
        reset_filters_on_page_change()
    st.session_state["pagina_dashboard"] = page


# Valor inicial da navegação
if "pagina_dashboard" not in st.session_state:
    st.session_state["pagina_dashboard"] = "🏠 Home"

selected_page = st.session_state["pagina_dashboard"]

with nav_col:
    st.markdown('<div class="site-nav">', unsafe_allow_html=True)
    nav1, nav2, nav3 = st.columns(3, gap="small")

    with nav1:
        st.button(
            "Visão Geral",
            key="nav_visao_geral",
            type="primary" if selected_page == "🏠 Home" else "secondary",
            use_container_width=True,
            on_click=set_dashboard_page,
            args=("🏠 Home",),
        )

    with nav2:
        st.button(
            "Remuneração",
            key="nav_remuneracao",
            type="primary" if selected_page == "💰 Salário" else "secondary",
            use_container_width=True,
            on_click=set_dashboard_page,
            args=("💰 Salário",),
        )

    with nav3:
        st.button(
            "Condições de Trabalho",
            key="nav_condicoes_trabalho",
            type="primary" if selected_page == "💼 Trabalho" else "secondary",
            use_container_width=True,
            on_click=set_dashboard_page,
            args=("💼 Trabalho",),
        )
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown("<hr style='margin: 2px 0 8px 0; border-color: #E5EAE6;'>", unsafe_allow_html=True)

# ============================================================
# CARREGAMENTO E FILTROS COMPACTOS
# ============================================================

try:
    bases = load_data(str(FILE), FILE.stat().st_mtime if FILE.exists() else 0)
except Exception as exc:
    st.error(str(exc))
    st.stop()

available_years = [y for y in ["2022", "2023", "2024"] if y in bases]

# Uma UF clicada no mapa é aplicada aos filtros no início do próximo ciclo.
if st.session_state.get("_uf_pendente_mapa"):
    uf_mapa = st.session_state.pop("_uf_pendente_mapa")
    st.session_state["filtro_regiao"] = "Todas"
    st.session_state["filtro_estados"] = [uf_mapa]


f_year, f_region, f_state, f_seniority = st.columns(
    [1.55, 1.05, 0.95, 1.15], gap="small", vertical_alignment="bottom"
)

with f_year:
    years = st.multiselect(
        "ANO DA PESQUISA",
        available_years,
        default=available_years,
        key="filtro_anos",
    )

if not years:
    st.warning("Selecione pelo menos um ano.")
    st.stop()

all_data = pd.concat([bases[y] for y in years], ignore_index=True)

region_order = ["Norte", "Nordeste", "Centro-oeste", "Sudeste", "Sul"]
regions = [r for r in region_order if r in all_data["Região"].dropna().unique()]

with f_region:
    selected_region = st.selectbox("REGIÃO", ["Todas"] + regions, key="filtro_regiao")

state_source = (
    all_data if selected_region == "Todas" else all_data[all_data["Região"] == selected_region]
)
ufs = sorted(state_source["UF"].dropna().unique().tolist())

with f_state:
    # Sem UFs selecionadas = todos os estados.
    # O placeholder "Todas" mantém o visual limpo, semelhante ao filtro Região.
    selected_ufs = st.multiselect(
        "ESTADO",
        options=ufs,
        default=[],
        placeholder="Todas",
        help="Sem selecionar uma UF, o painel considera todos os estados. Selecione uma ou mais UFs para filtrar e comparar.",
        key="filtro_estados",
    )

# Lista efetiva de UFs filtradas. Vazia significa que todas estão incluídas.
selected_ufs = selected_ufs or []

seniority_clean = clean(all_data["senioridade"]).dropna().unique().tolist()
seniority_default_order = ["Júnior", "Pleno", "Sênior", "Especialista", "Gestor"]
seniorities = [s for s in seniority_default_order if s in seniority_clean] + sorted(
    set(seniority_clean) - set(seniority_default_order)
)

with f_seniority:
    selected_seniority = st.selectbox(
        "SENIORIDADE", ["Todas"] + seniorities, key="filtro_senioridade"
    )

map_data = all_data.copy()
if selected_region != "Todas":
    map_data = map_data[map_data["Região"] == selected_region]
if selected_seniority != "Todas":
    map_data = map_data[clean(map_data["senioridade"]) == selected_seniority]

data = map_data.copy()
if selected_ufs:
    data = data[data["UF"].isin(selected_ufs)]

if data.empty:
    st.info("Sem registros para a combinação de filtros selecionada.")
    st.stop()

# ============================================================
# ABA 1: HOME — QUEM SÃO E ONDE ESTÃO OS PROFISSIONAIS?
# ============================================================

if selected_page == "🏠 Home":
    total_resp = len(data)
    uf_counts = data["UF"].dropna().value_counts()
    top_uf = uf_counts.index[0] if not uf_counts.empty else "—"
    top_uf_pct = (uf_counts.iloc[0] / uf_counts.sum() * 100) if not uf_counts.empty else 0.0

    gender_valid = data[data["Gênero"].isin(["Masculino", "Feminino"])]["Gênero"]
    fem_pct = (gender_valid == "Feminino").mean() * 100 if not gender_valid.empty else 0.0

    edu_valid = clean(data["escolaridade"]).dropna()
    pos_pct = (
        edu_valid.str.contains("Pós-graduação|Mestrado|Doutorado", case=False, na=False).mean() * 100
        if not edu_valid.empty
        else 0.0
    )

    col_left, col_right = st.columns([1.0, 1.15], gap="medium")

    with col_left:
        d_vol = data[["ano", "senioridade"]].copy()
        d_vol["Senioridade"] = clean(d_vol["senioridade"]).fillna("Sem nível / N.I.")
        vol_tab = d_vol.groupby(["ano", "Senioridade"]).size().reset_index(name="Participantes")

        fig_vol = px.bar(
            vol_tab,
            x="ano",
            y="Participantes",
            color="Senioridade",
            barmode="stack",
            text_auto=True,
            color_discrete_sequence=[DARK, BLUE, GREEN, CYAN, GREEN_LIGHT],
            title="1. Respondentes por Ano e Senioridade",
            labels={"ano": "", "Participantes": "Respondentes"},
        )
        fig_vol.update_traces(textfont_size=14, textposition="inside")
        style_fig(fig_vol, height=260, top=32, bottom=26, left=46, right=12, font_size=13)
        show_chart_info(fig_vol)
        st.plotly_chart(
            fig_vol, use_container_width=True, config={"displayModeBar": False})

        age = data[["idade", "Gênero"]].copy()
        age["Idade"] = pd.to_numeric(
            clean(age["idade"]).str.extract(r"(\d{2})")[0], errors="coerce"
        )
        age = age[age["Idade"].between(18, 80) & age["Gênero"].isin(["Masculino", "Feminino"])]

        if not age.empty:
            age["Faixa Etária"] = pd.cut(
                age["Idade"],
                bins=[17, 22, 27, 32, 37, 42, 47, 52, 80],
                labels=["18–22", "23–27", "28–32", "33–37", "38–42", "43–47", "48–52", "53+"],
            )
            age_tab = (
                age.groupby(["Faixa Etária", "Gênero"], observed=False)
                .size()
                .rename("Participantes")
                .reset_index()
            )
            fig_age = go.Figure()
            for g_label, color, sign in [("Masculino", DARK, -1), ("Feminino", BLUE, 1)]:
                sub = age_tab[age_tab["Gênero"] == g_label].copy()
                fig_age.add_trace(
                    go.Bar(
                        y=sub["Faixa Etária"].astype(str),
                        x=sub["Participantes"] * sign,
                        name=g_label,
                        orientation="h",
                        marker_color=color,
                        customdata=sub["Participantes"],
                        hovertemplate=(
                            f"Faixa: %{{y}}<br>Gênero: {g_label}"
                            "<br>Participantes: %{customdata:,}<extra></extra>"
                        ),
                    )
                )
            fig_age.update_layout(
                title="3. Pirâmide Etária por Gênero",
                barmode="relative",
                xaxis_title="← Masculino | Feminino →",
                yaxis_title="",
                legend=dict(orientation="h", y=1.13, x=0),
            )
            style_fig(fig_age, height=290, top=38, bottom=28, left=50, right=12, font_size=13)
            show_chart_info(fig_age)
            st.plotly_chart(
                fig_age, use_container_width=True, config={"displayModeBar": False})

    with col_right:
        # Título e ícone de explicação ficam na mesma linha, acima do mapa.
        show_chart_info(
            None,
            title="2. Distribuição Geográfica por UF (%)",
            description=(
                "O mapa coroplético apresenta a distribuição dos participantes por Unidade "
                "da Federação (UF). Cada estado recebe uma cor conforme sua participação "
                "percentual no total de respondentes com UF identificada, considerando os "
                "filtros ativos. Tons mais escuros indicam maior participação relativa; tons "
                "mais claros indicam menor participação. Passe o mouse sobre um estado para "
                "consultar o número de participantes e o percentual correspondente. Ao clicar "
                "em uma UF, os demais gráficos passam a considerar esse estado. O mapa descreve "
                "somente os participantes da pesquisa, não a população total do estado."
            ),
        )
        # O mapa e a comparação acompanham o filtro multisseleção de ESTADO.
        render_state_map(map_data, height=315)

        if selected_ufs and len(selected_ufs) >= 2:
            state_comp = (
                data[data["UF"].isin(selected_ufs)]
                .groupby("UF")
                .size()
                .rename("Participantes")
                .reset_index()
            )
            total_selected = int(state_comp["Participantes"].sum())
            state_comp["Participação (%)"] = (
                state_comp["Participantes"] / total_selected * 100
                if total_selected else 0
            )
            state_comp = state_comp.sort_values("Participantes", ascending=True)
            fig_state_comp = px.bar(
                state_comp,
                x="Participantes",
                y="UF",
                orientation="h",
                color="Participantes",
                color_continuous_scale=[[0.0, CYAN], [0.55, BLUE], [1.0, DARK]],
                text="Participantes",
                custom_data=["Participação (%)"],
                title=f"Comparação entre {len(selected_ufs)} estados selecionados",
                labels={"UF": "Estado", "Participantes": "Respondentes"},
            )
            fig_state_comp.update_traces(
                texttemplate="%{text:,}",
                textposition="outside",
                cliponaxis=False,
                hovertemplate=(
                    "<b>%{y}</b><br>Participantes: %{x:,}"
                    "<br>Participação entre os estados selecionados: %{customdata[0]:.1f}%"
                    "<extra></extra>"
                ),
            )
            fig_state_comp.update_layout(coloraxis_showscale=False)
            style_fig(
                fig_state_comp,
                height=min(180 + 30 * len(selected_ufs), 420),
                top=48, bottom=28, left=48, right=55,
            )
            show_chart_info(fig_state_comp)
            st.plotly_chart(
                fig_state_comp,
                use_container_width=True,
                config={"displayModeBar": False},
            )
        elif selected_ufs:
            st.caption(
                f"Filtro aplicado: {selected_ufs[0]}. Selecione mais estados no campo ESTADO "
                "para compará-los."
            )
        else:
            st.caption(
                ""
                ""
            )

        edu = data[["ano", "escolaridade"]].copy()
        edu["Escolaridade"] = clean(edu["escolaridade"])
        edu = edu.dropna(subset=["Escolaridade"])

        if not edu.empty:
            edu_tab = edu.groupby(["ano", "Escolaridade"]).size().reset_index(name="Participantes")
            edu_tab["Participação (%)"] = (
                edu_tab["Participantes"]
                / edu_tab.groupby("ano")["Participantes"].transform("sum")
                * 100
            )
            edu_order = (
                edu_tab.groupby("Escolaridade")["Participantes"]
                .sum()
                .sort_values(ascending=False)
                .index.tolist()
            )
            fig_edu = px.bar(
                edu_tab,
                x="Participação (%)",
                y="Escolaridade",
                color="ano",
                barmode="group",
                orientation="h",
                category_orders={"ano": available_years, "Escolaridade": edu_order},
                color_discrete_map=PALETTE_YEARS,
                hover_data={"Participantes": ":,", "Participação (%)": ":.1f"},
                title="4. Escolaridade por Ano (%)",
                labels={"ano": "", "Participação (%)": "%"},
            )
            fig_edu.update_xaxes(ticksuffix="%")
            fig_edu.update_yaxes(title="", autorange="reversed")
            style_fig(fig_edu, height=280, top=32, bottom=26, left=165, right=14, font_size=13)
            show_chart_info(fig_edu)
            st.plotly_chart(
                fig_edu, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# ABA 2: SALÁRIO — COMO SE DISTRIBUI E O QUE EXPLICA A RENDA?
# ============================================================

elif selected_page == "💰 Salário":
    d_sal = data[data["salario"].notna()].copy()
    d_sal["Faixa Salarial"] = clean(d_sal["salario"])
    d_sal = d_sal.dropna(subset=["Faixa Salarial"])

    if d_sal.empty:
        st.info("Sem dados salariais para os filtros selecionados.")
        st.stop()

    mediana_geral = d_sal["Salário Estimado"].median()
    med_clt = d_sal[d_sal["Situação Trabalho"] == "Empregado (CLT)"]["Salário Estimado"].median()
    med_pj = d_sal[d_sal["Situação Trabalho"] == "Empreendedor / PJ (CNPJ)"]["Salário Estimado"].median()
    clt_pct = (
        (d_sal["Situação Trabalho"].dropna() == "Empregado (CLT)").mean() * 100
        if d_sal["Situação Trabalho"].notna().any()
        else 0.0
    )

    cargo_valid = d_sal.dropna(subset=["Cargo Padronizado"])
    cargo_meds = (
        cargo_valid.groupby("Cargo Padronizado")
        .agg(Mediana=("Salário Estimado", "median"), N=("Salário Estimado", "size"))
        .query("N >= 10")
        .sort_values("Mediana", ascending=False)
    )
    top_cargo_nome = cargo_meds.index[0] if not cargo_meds.empty else "—"
    top_cargo_val = format_brl(cargo_meds["Mediana"].iloc[0]) if not cargo_meds.empty else "—"

    col_a, col_b = st.columns([1, 1], gap="small")

    with col_a:
        sal_tab = pd.crosstab(d_sal["Faixa Salarial"], d_sal["ano"])
        sal_tab = sal_tab.reindex(salary_order(sal_tab.index))
        sal_pct = sal_tab.div(sal_tab.sum(axis=0), axis=1) * 100

        fig_sal_year = px.imshow(
            sal_pct,
            text_auto=".1f",
            aspect="auto",
            color_continuous_scale=[[0.0, "#F2F7F4"], [0.45, CYAN], [0.75, BLUE], [1.0, DARK]],
            labels={"x": "", "y": "", "color": "%"},
            title="1. Faixas Salariais por Ano (%)",
        )
        fig_sal_year.update_traces(
            textfont=dict(size=14),
            hovertemplate="Faixa: %{y}<br>Ano: %{x}<br>Participação: %{z:.1f}%<extra></extra>",
        )
        fig_sal_year.update_xaxes(side="top")
        fig_sal_year.update_yaxes(tickmode="linear", dtick=1)
        fig_sal_year.update_layout(
            coloraxis_colorbar=dict(ticksuffix="%", thickness=12, tickfont=dict(size=12))
        )
        style_fig(fig_sal_year, height=350, top=36, bottom=30, left=190, right=18, font_size=13)
        show_chart_info(fig_sal_year)
        st.plotly_chart(
            fig_sal_year, use_container_width=True, config={"displayModeBar": False})

    with col_b:
        if len(years) >= 2:
            y_start, y_end = years[0], years[-1]
            ordered_bands = salary_order(sal_pct.index)
            diff_df = pd.DataFrame(
                {
                    "Faixa Salarial": ordered_bands,
                    "Variação (p.p.)": (
                        sal_pct.loc[ordered_bands, y_end] - sal_pct.loc[ordered_bands, y_start]
                    ).values,
                }
            )
            diff_df["Direção"] = diff_df["Variação (p.p.)"].apply(
                lambda v: f"Alta ({y_end})" if v >= 0 else f"Queda ({y_end})"
            )
            fig_diff = px.bar(
                diff_df,
                x="Variação (p.p.)",
                y="Faixa Salarial",
                orientation="h",
                color="Direção",
                text="Variação (p.p.)",
                color_discrete_map={
                    f"Alta ({y_end})": GREEN,
                    f"Queda ({y_end})": CYAN,
                },
                title=f"2. Variação por Faixa: {y_start} → {y_end} (p.p.)",
            )
            fig_diff.update_traces(
                texttemplate="%{x:+.1f}",
                textposition="outside",
                cliponaxis=False,
                textfont_size=12,
            )
            fig_diff.add_vline(x=0, line_width=1.4, line_color=DARK)
            fig_diff.update_yaxes(title="", autorange="reversed", tickmode="linear", dtick=1)
            fig_diff.update_xaxes(title="Pontos percentuais (p.p.)")
            fig_diff.update_layout(legend=dict(orientation="h", y=1.13, x=0, title=""))
            style_fig(fig_diff, height=350, top=38, bottom=32, left=190, right=48, font_size=13)
            show_chart_info(fig_diff)
            st.plotly_chart(
                fig_diff, use_container_width=True, config={"displayModeBar": False})
        else:
            # Com apenas um ano selecionado, mostrar a distribuição salarial daquele ano
            # em vez de deixar o espaço vazio com uma caixa de aviso.
            ano_atual = str(years[0]) if years else str(available_years[-1])
            if ano_atual in sal_pct.columns:
                ano_tab = (
                    sal_tab[ano_atual]
                    .rename("Participantes")
                    .reset_index()
                )
                total_ano = ano_tab["Participantes"].sum()
                ano_tab["Participação (%)"] = (
                    ano_tab["Participantes"] / total_ano * 100
                    if total_ano else 0
                )
                ano_tab = ano_tab.sort_values("Participação (%)", ascending=True)

                fig_ano_sal = px.bar(
                    ano_tab,
                    x="Participação (%)",
                    y="Faixa Salarial",
                    orientation="h",
                    text=ano_tab["Participação (%)"].map(lambda v: f"{v:.1f}%"),
                    color="Participação (%)",
                    color_continuous_scale=[[0.0, CYAN], [0.55, BLUE], [1.0, DARK]],
                    hover_data={
                        "Participantes": ":,",
                        "Participação (%)": ":.1f",
                    },
                    title=f"2. Distribuição salarial em {ano_atual}",
                    labels={"Participação (%)": "Participação (%)"},
                )
                fig_ano_sal.update_traces(
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate=(
                        "Faixa salarial: %{y}<br>"
                        "Participantes: %{customdata[0]:,}<br>"
                        "Participação: %{x:.1f}%<extra></extra>"
                    ),
                )
                fig_ano_sal.update_layout(coloraxis_showscale=False)
                style_fig(
                    fig_ano_sal, height=350, top=32, bottom=28,
                    left=205, right=60,
                )
                show_chart_info(fig_ano_sal)
                st.plotly_chart(
                    fig_ano_sal,
                    use_container_width=True,
                    config={"displayModeBar": False},
                )
            else:
                st.warning("Não há dados salariais para o ano selecionado.")

    col_c, col_d = st.columns([1, 1], gap="small")

    with col_c:
        d_sit = d_sal.dropna(subset=["Situação Trabalho"]).copy()
        if not d_sit.empty:
            sit_tab = (
                d_sit.groupby("Situação Trabalho")
                .agg(
                    Mediana=("Salário Estimado", "median"),
                    Participantes=("Salário Estimado", "size"),
                )
                .query("Participantes >= 10")
                .sort_values("Mediana", ascending=True)
                .reset_index()
            )
            if not sit_tab.empty:
                max_sit = sit_tab["Mediana"].max()
                fig_sit = px.bar(
                    sit_tab,
                    x="Mediana",
                    y="Situação Trabalho",
                    orientation="h",
                    text=sit_tab["Mediana"].apply(format_brl),
                    color="Mediana",
                    color_continuous_scale=[[0.0, CYAN], [0.55, BLUE], [1.0, DARK]],
                    hover_data={"Participantes": ":,", "Mediana": False},
                    title="3. Mediana Salarial por Situação de Trabalho",
                    labels={"Situação Trabalho": "", "Mediana": ""},
                )
                fig_sit.update_traces(
                    textposition="outside",
                    cliponaxis=False,
                    textfont=dict(size=14, color=DARK),
                )
                fig_sit.update_xaxes(
                    tickprefix="R$ ",
                    tickformat=",.0f",
                    range=[0, max(max_sit * 1.28, 4000)],
                )
                fig_sit.update_layout(coloraxis_showscale=False)
                style_fig(fig_sit, height=350, top=36, bottom=30, left=185, right=52, font_size=13)
                show_chart_info(fig_sit)
                st.plotly_chart(
                    fig_sit, use_container_width=True, config={"displayModeBar": False})

    with col_d:
        d_cargo = d_sal.dropna(subset=["Cargo Padronizado"]).copy()
        if not d_cargo.empty:
            cargo_tab = (
                d_cargo.groupby("Cargo Padronizado")
                .agg(
                    Mediana=("Salário Estimado", "median"),
                    Participantes=("Salário Estimado", "size"),
                )
                .query("Participantes >= 10")
                .sort_values(["Mediana", "Participantes"], ascending=[True, True])
                .tail(8)
                .reset_index()
            )
            if not cargo_tab.empty:
                max_cargo = cargo_tab["Mediana"].max()
                fig_cargo = go.Figure()
                for _, row in cargo_tab.iterrows():
                    fig_cargo.add_trace(
                        go.Scatter(
                            x=[0, row["Mediana"]],
                            y=[row["Cargo Padronizado"], row["Cargo Padronizado"]],
                            mode="lines",
                            line=dict(color=GREEN_LIGHT, width=4.5),
                            hoverinfo="skip",
                            showlegend=False,
                        )
                    )
                fig_cargo.add_trace(
                    go.Scatter(
                        x=cargo_tab["Mediana"],
                        y=cargo_tab["Cargo Padronizado"],
                        mode="markers+text",
                        marker=dict(color=GREEN, size=11, line=dict(color=DARK, width=1.2)),
                        text=cargo_tab["Mediana"].apply(lambda v: f"  {format_brl(v)}"),
                        textposition="middle right",
                        textfont=dict(size=14, color=DARK),
                        cliponaxis=False,
                        customdata=cargo_tab[["Participantes"]].to_numpy(),
                        hovertemplate=(
                            "<b>%{y}</b><br>Mediana estimada: R$ %{x:,.0f}"
                            "<br>Participantes: %{customdata[0]:,}<extra></extra>"
                        ),
                        showlegend=False,
                    )
                )
                fig_cargo.update_layout(
                    title="4. Mediana Salarial Estimada por Cargo (Top 8)",
                    xaxis_title="",
                    yaxis_title="",
                )
                fig_cargo.update_xaxes(
                    tickprefix="R$ ",
                    tickformat=",.0f",
                    range=[0, max(max_cargo * 1.28, 4000)],
                )
                style_fig(fig_cargo, height=350, top=36, bottom=30, left=18, right=78, font_size=13)
                show_chart_info(fig_cargo)
                st.plotly_chart(
                    fig_cargo, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# ABA 3: TRABALHO — MODELOS, SALÁRIO POR MODELO, SATISFAÇÃO E EVOLUÇÃO DAS DORES
# Storytelling em Z:
# 1. Modelos de Trabalho por Ano      -> 2. Mediana Salarial por Modelo (Quem ganha mais?)
# 3. Satisfação por Modelo            -> 4. Evolução dos Motivos de Insatisfação (Linha do tempo interativa)
# ============================================================

else:
    d_work = data[data["Modelo Atual"].notna()].copy()

    if d_work.empty:
        st.info("Sem registros de modelo de trabalho para os filtros selecionados.")
        st.stop()

    remoto_pct = (d_work["Modelo Atual"] == "100% Remoto").mean() * 100

    wm_sal_summary = (
        d_work[d_work["Salário Estimado"].notna()]
        .groupby("Modelo Atual")
        .agg(Mediana=("Salário Estimado", "median"), N=("Salário Estimado", "size"))
        .sort_values("Mediana", ascending=False)
    )
    top_wm_nome = wm_sal_summary.index[0] if not wm_sal_summary.empty else "—"
    top_wm_val = format_brl(wm_sal_summary["Mediana"].iloc[0]) if not wm_sal_summary.empty else "—"

    sat_valid = d_work["Satisfação"].dropna()
    sat_geral_pct = (sat_valid == "Sim").mean() * 100 if not sat_valid.empty else 0.0

    reasons_list = extract_dissatisfaction_reasons(d_work["motivo_insatisfacao"])
    top_reason = pd.Series(reasons_list).value_counts().index[0] if reasons_list else "—"

    # Grade 2x2: composição do trabalho, satisfação, remuneração e insatisfação.
    c1, c2 = st.columns(2, gap="small")

    with c1:
        # 1º: Modelos de Trabalho por Ano (%)
        evol_tab = (
            d_work.groupby(["ano", "Modelo Atual"])
            .size()
            .reset_index(name="Participantes")
        )
        evol_tab["Participação (%)"] = (
            evol_tab["Participantes"]
            / evol_tab.groupby("ano")["Participantes"].transform("sum")
            * 100
        )
        fig_evol = px.bar(
            evol_tab,
            x="ano",
            y="Participação (%)",
            color="Modelo Atual",
            barmode="stack",
            text="Participação (%)",
            category_orders={"ano": available_years, "Modelo Atual": WORK_MODEL_ORDER},
            color_discrete_map=PALETTE_WORK_MODEL,
            hover_data={"Participantes": ":,", "Participação (%)": ":.1f"},
            title="1. Modelos de Trabalho por Ano (%)",
            labels={"ano": "", "Participação (%)": "%"},
        )
        fig_evol.update_traces(texttemplate="%{text:.0f}%", textposition="inside", textfont_size=12)
        fig_evol.update_yaxes(range=[0, 100], ticksuffix="%")
        style_fig(fig_evol, height=255, top=30, bottom=28, left=48, right=12, font_size=12)
        show_chart_info(fig_evol)
        st.plotly_chart(
            fig_evol, use_container_width=True, config={"displayModeBar": False})

    with c2:
        # 3º: Satisfação por Modelo de Trabalho (%)
        d_sat_wm = d_work[d_work["Satisfação"].notna()].copy()
        if not d_sat_wm.empty:
            sat_tab = (
                d_sat_wm.groupby(["Modelo Atual", "Satisfação"])
                .size()
                .reset_index(name="Participantes")
            )
            sat_tab["Participação (%)"] = (
                sat_tab["Participantes"]
                / sat_tab.groupby("Modelo Atual")["Participantes"].transform("sum")
                * 100
            )
            fig_sat_wm = px.bar(
                sat_tab,
                x="Participação (%)",
                y="Modelo Atual",
                color="Satisfação",
                barmode="stack",
                orientation="h",
                text="Participação (%)",
                category_orders={"Modelo Atual": WORK_MODEL_ORDER},
                color_discrete_map={"Sim": GREEN, "Não": CYAN},
                title="2. Satisfação por Modelo de Trabalho (%)",
                labels={"Modelo Atual": "", "Participação (%)": "%"},
            )
            fig_sat_wm.update_traces(texttemplate="%{text:.0f}%", textposition="inside", textfont_size=12)
            fig_sat_wm.update_xaxes(range=[0, 100], ticksuffix="%")
            fig_sat_wm.update_layout(legend=dict(orientation="h", y=1.14, x=0, title="Satisfeito?"))
            style_fig(fig_sat_wm, height=255, top=32, bottom=28, left=112, right=12, font_size=12)
            show_chart_info(fig_sat_wm)
            st.plotly_chart(
                fig_sat_wm, use_container_width=True, config={"displayModeBar": False})

    c3, c4 = st.columns(2, gap="small")

    with c3:
        # 2º: comparação temporal da remuneração estimada entre remoto e presencial.
        # A mediana é calculada separadamente para cada ano e modalidade.
        modelos_comparacao = ["100% Remoto", "Híbrido Flexível", "Híbrido Fixo", "100% Presencial"]
        d_comp_sal = d_work[
            d_work["Salário Estimado"].notna()
            & d_work["Modelo Atual"].isin(modelos_comparacao)
        ].copy()

        if not d_comp_sal.empty:
            d_comp_sal["Salário Estimado"] = pd.to_numeric(
                d_comp_sal["Salário Estimado"], errors="coerce"
            )
            d_comp_sal = d_comp_sal.dropna(subset=["Salário Estimado"])
            d_comp_sal["ano"] = d_comp_sal["ano"].astype(str)

        if not d_comp_sal.empty:
            resumo_sal_ano = (
                d_comp_sal
                .groupby(["ano", "Modelo Atual"], observed=False)
                .agg(
                    Mediana=("Salário Estimado", "median"),
                    Participantes=("Salário Estimado", "size"),
                )
                .reset_index()
            )

            anos_grafico = [
                str(a) for a in available_years
                if str(a) in resumo_sal_ano["ano"].unique()
            ]

            fig_wm_sal = go.Figure()
            # Paleta padrão do painel: DARK, BLUE e CYAN.
            # O presencial reutiliza DARK com traço pontilhado para manter a paleta
            # de três cores e continuar distinguível na legenda.
            cores_modelos = {
                "100% Remoto": DARK,
                "Híbrido Flexível": BLUE,
                "Híbrido Fixo": CYAN,
                "100% Presencial": DARK,
            }
            estilos_modelos = {
                "100% Remoto": "solid",
                "Híbrido Flexível": "solid",
                "Híbrido Fixo": "solid",
                "100% Presencial": "dash",
            }
            simbolos_modelos = {
                "100% Remoto": "circle",
                "Híbrido Flexível": "square",
                "Híbrido Fixo": "diamond",
                "100% Presencial": "triangle-up",
            }

            for modelo in modelos_comparacao:
                serie = (
                    resumo_sal_ano[resumo_sal_ano["Modelo Atual"] == modelo]
                    .set_index("ano")
                    .reindex(anos_grafico)
                    .reset_index()
                )
                serie = serie.dropna(subset=["Mediana"])

                if serie.empty:
                    continue

                fig_wm_sal.add_trace(
                    go.Scatter(
                        x=serie["ano"],
                        y=serie["Mediana"],
                        mode="lines+markers+text",
                        name=modelo,
                        line=dict(
                            color=cores_modelos[modelo],
                            width=3,
                            dash=estilos_modelos[modelo],
                        ),
                        marker=dict(
                            size=10,
                            color=cores_modelos[modelo],
                            symbol=simbolos_modelos[modelo],
                        ),
                        text=serie["Mediana"].apply(format_brl),
                        textposition="top center",
                        textfont=dict(size=12, color=DARK),
                        customdata=serie[["Participantes"]].to_numpy(),
                        hovertemplate=(
                            "<b>%{fullData.name}</b><br>"
                            "Ano: %{x}<br>"
                            "Mediana salarial estimada: R$ %{y:,.0f}<br>"
                            "Participantes: %{customdata[0]:,}"
                            "<extra></extra>"
                        ),
                    )
                )

            fig_wm_sal.update_layout(
                title="3. Quanto se ganha em cada modelo de trabalho?",
                xaxis_title="Ano da pesquisa",
                yaxis_title="Mediana salarial estimada (R$)",
                hovermode="x unified",
                legend_title_text="Modelo de trabalho",
            )
            fig_wm_sal.update_yaxes(
                tickprefix="R$ ",
                tickformat=",.0f",
                rangemode="tozero",
            )
            fig_wm_sal.update_xaxes(
                categoryorder="array",
                categoryarray=anos_grafico,
            )
            style_fig(
                fig_wm_sal, height=370, top=38, bottom=38,
                left=82, right=28, font_size=12,
            )
            show_chart_info(fig_wm_sal)
            st.plotly_chart(
                fig_wm_sal,
                use_container_width=True,
                config={"displayModeBar": False},
            )

    with c4:
        # 4º: Motivos de insatisfação — comparação entre as edições
        mot_year_df = extract_dissatisfaction_by_year(d_work)
        if not mot_year_df.empty:
            timeline_years = [
                y for y in ["2022", "2023", "2024"]
                if y in mot_year_df["ano"].unique()
            ]
            # Limita aos seis motivos mais citados para manter o painel compacto.
            reason_order = (
                mot_year_df.groupby("Motivo")["Respondentes"]
                .sum().sort_values(ascending=False).head(6)
                .sort_values(ascending=True).index.tolist()
            )
            mot_year_df = mot_year_df[mot_year_df["Motivo"].isin(reason_order)].copy()
            mot_year_df["ano"] = pd.Categorical(
                mot_year_df["ano"], categories=timeline_years, ordered=True
            )
            # A animação gera uma barra temporal na parte inferior do gráfico,
            # permitindo avançar/voltar entre 2022, 2023 e 2024.
            mot_year_df["ano"] = mot_year_df["ano"].astype(str)
            max_pct = max(float(mot_year_df["Participação (%)"].max()), 1.0)
            fig_motivos = px.bar(
                mot_year_df,
                x="Participação (%)",
                y="Motivo",
                orientation="h",
                animation_frame="ano",
                animation_group="Motivo",
                color="ano",
                text="Participação (%)",
                category_orders={"ano": timeline_years, "Motivo": reason_order},
                color_discrete_map={year: CYAN for year in timeline_years},
                custom_data=["Respondentes", "Base de respondentes", "ano"],
                title="4. Motivos de insatisfação: evolução por ano",
                labels={
                    "Participação (%)": "Respondentes que citaram o motivo (%)",
                    "Motivo": "",
                    "ano": "Ano",
                },
            )
            fig_motivos.update_traces(
                texttemplate="%{text:.1f}%",
                textposition="outside",
                cliponaxis=False,
                textfont=dict(size=13, color=DARK),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Ano: %{customdata[2]}<br>"
                    "Pessoas que citaram: %{customdata[0]:,}<br>"
                    "Base com motivo informado: %{customdata[1]:,}<br>"
                    "Participação: %{x:.1f}%<extra></extra>"
                ),
            )
            fig_motivos.update_xaxes(
                ticksuffix="%",
                range=[0, max_pct * 1.18],
                title="Participação (%)",
                tickfont=dict(size=11),
                title_font=dict(size=12),
            )
            fig_motivos.update_yaxes(
                title="", categoryorder="array",
                categoryarray=reason_order, autorange="reversed",
                automargin=True, tickfont=dict(size=11),
            )
            fig_motivos.update_layout(
                showlegend=False,
                bargap=0.28,
                margin=dict(l=190, r=35, t=32, b=62),
                height=285,
                sliders=[dict(
                    active=0,
                    currentvalue={"prefix": "Ano selecionado: ", "font": {"size": 11, "color": DARK}},
                    pad={"t": 22, "b": 4},
                    len=0.88,
                    x=0.06,
                    steps=[dict(
                        method="animate",
                        args=[[year], {"mode": "immediate", "frame": {"duration": 450, "redraw": True}, "transition": {"duration": 250}}],
                        label=year,
                    ) for year in timeline_years],
                )],
                updatemenus=[dict(
                    type="buttons", showactive=False,
                    x=0.98, y=-0.18, xanchor="right", yanchor="top",
                    buttons=[
                        dict(label="▶", method="animate", args=[None, {"fromcurrent": True, "frame": {"duration": 700, "redraw": True}, "transition": {"duration": 300}}]),
                        dict(label="Ⅱ", method="animate", args=[[None], {"mode": "immediate", "frame": {"duration": 0, "redraw": False}, "transition": {"duration": 0}}]),
                    ],
                )],
            )
            style_fig(fig_motivos, height=345, top=32, bottom=62, left=190, right=35, font_size=12)
            show_chart_info(fig_motivos)
            st.plotly_chart(
                fig_motivos, use_container_width=True,
                config={"displayModeBar": False},
            )