import re
import unicodedata
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="Panorama sobre o mercado de trabalho brasileiro na área de dados/TI",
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
        out["Intenção"] = out["intencao_mudanca"].apply(simplify_intention)
        out["Salário Estimado"] = out["salario"].apply(estimate_salary_midpoint)
        bases[year] = out

    if not bases:
        raise ValueError(
            f"Não encontrei abas válidas de 2022, 2023 ou 2024. Abas disponíveis: {', '.join(book.sheet_names)}"
        )

    return bases


# ============================================================
# ESTILO PADRÃO DOS GRÁFICOS PLOTLY (FONTES MAIORES E MAIOR ÁREA)
# ============================================================


def style_fig(fig, height=265, top=38, bottom=28, left=40, right=18):
    fig.update_layout(
        template="plotly_white",
        height=height,
        autosize=True,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", color=DARK, size=13),
        title=dict(font=dict(size=15.5, color=DARK), x=0.01, xanchor="left"),
        margin=dict(l=left, r=right, t=top, b=bottom),
        hoverlabel=dict(bgcolor="white", font_size=13, font_color=DARK),
        legend=dict(
            font=dict(size=12.5, color=DARK),
            title_font=dict(size=12.5, color=DARK),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#E8EFE9",
        zerolinecolor="#C9D3CB",
        tickfont=dict(size=12.5, color=DARK),
        title_font=dict(size=13, color=DARK),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#E8EFE9",
        zerolinecolor="#C9D3CB",
        tickfont=dict(size=12.5, color=DARK),
        title_font=dict(size=13, color=DARK),
    )
    return fig


# ============================================================
# MAPA DO BRASIL INTERATIVO (CLIQUE FILTRA OS DEMAIS GRÁFICOS)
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


def render_state_map(df, active_uf="Todos", height=265):
    d = df[df["UF"].str.fullmatch(r"[A-Z]{2}", na=False)].copy()
    if d.empty:
        st.info("Sem UFs identificadas para os filtros selecionados.")
        return None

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
            margin=dict(l=0, r=0, t=4, b=0),
            paper_bgcolor="white",
            font=dict(size=12.5, color=DARK),
            coloraxis_colorbar=dict(
                title="%",
                ticksuffix="%",
                thickness=12,
                len=0.82,
                tickfont=dict(size=12, color=DARK),
                title_font=dict(size=12.5, color=DARK),
            ),
        )
        event = st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": False},
            on_select="rerun",
            selection_mode="points",
            key="mapa_brasil_interativo",
        )
        if event and event.selection and event.selection.points:
            pt = event.selection.points[0]
            clicked = pt.get("location") or pt.get("hovertext")
            if clicked:
                clicked_uf = str(clicked).upper()
                return "Todos" if clicked_uf == active_uf else clicked_uf
        return None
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
        fig.update_traces(
            texttemplate="%{text:.1f}%",
            textposition="outside",
            textfont=dict(size=12.5, color=DARK),
        )
        style_fig(fig, height=height, top=14, bottom=24, left=34, right=48)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        return None


# ============================================================
# CSS CUSTOMIZADO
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
        padding: 0.35rem 1.2rem 0.5rem 1.2rem;
        max-width: 100%;
        background-color: #FFFFFF;
    }

    [data-testid="stImage"] {
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        height: 54px !important;
        max-height: 54px !important;
        background: transparent !important;
        padding: 0 !important;
        margin: 0 !important;
    }
    [data-testid="stImage"] img {
        max-height: 48px !important;
        width: auto !important;
        max-width: 100% !important;
        object-fit: contain !important;
    }

    .top-header-title {
        height: 54px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: clamp(14.5px, 1.2vw, 19px);
        font-weight: 700;
        color: var(--dark);
        text-align: center;
        line-height: 1.2;
        padding: 0 8px;
    }

    div[data-testid="stRadio"] {
        height: 54px !important;
        min-height: 54px !important;
        max-height: 54px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-end !important;
        margin: 0 !important;
    }
    div[data-testid="stRadio"] > div {
        height: 54px;
        display: flex;
        align-items: center;
        justify-content: flex-end;
    }
    div[data-testid="stRadio"] [role="radiogroup"] {
        display: flex !important;
        flex-direction: row !important;
        align-items: center !important;
        justify-content: flex-end !important;
        gap: 20px !important;
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label {
        padding: 6px 10px !important;
        margin: 0 !important;
        background: transparent !important;
        color: #3D4852 !important;
        cursor: pointer !important;
        white-space: nowrap !important;
        border-bottom: 2px solid transparent !important;
        border-radius: 0 !important;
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
        border-bottom: 2px solid var(--blue) !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label:hover {
        color: var(--blue) !important;
    }
    div[data-testid="stRadio"] [role="radiogroup"] > label p,
    div[data-testid="stRadio"] [role="radiogroup"] > label span {
        font-size: 14.5px !important;
        font-weight: 600 !important;
        margin: 0 !important;
        color: inherit !important;
    }

    /* Representação visual com ícone e contagem de participantes */
    .participants-card {
        background: var(--bg-soft);
        border: 1px solid var(--gray-border);
        border-left: 5px solid var(--green);
        border-radius: 10px;
        padding: 10px 14px;
        margin-bottom: 8px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
    }
    .participants-left {
        display: flex;
        align-items: center;
        gap: 11px;
    }
    .participants-icon {
        width: 42px;
        height: 42px;
        border-radius: 10px;
        background: var(--green);
        color: #FFFFFF;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 20px;
        flex-shrink: 0;
    }
    .participants-label {
        font-size: 12px;
        font-weight: 700;
        color: var(--dark);
        text-transform: uppercase;
        letter-spacing: 0.3px;
    }
    .participants-num {
        font-size: 23px;
        font-weight: 800;
        color: var(--green);
        line-height: 1.1;
    }
    .year-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        justify-content: flex-end;
    }
    .year-chip {
        background: #FFFFFF;
        border: 1px solid var(--gray-border);
        border-radius: 8px;
        padding: 4px 9px;
        font-size: 12px;
        color: var(--dark);
        font-weight: 600;
    }
    .year-chip b {
        color: var(--blue);
    }

    div[data-testid="stSelectbox"] label,
    div[data-testid="stMultiSelect"] label {
        font-weight: 700 !important;
        color: var(--dark) !important;
        font-size: 11.5px !important;
        margin-bottom: 2px !important;
    }
    div[data-testid="stPlotlyChart"] {
        margin-bottom: 4px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# CABEÇALHO SUPERIOR (LOGO + TÍTULO CENTRAL + ABAS)
# ============================================================

logo_col, title_col, nav_col = st.columns([0.20, 0.48, 0.32], gap="small", vertical_alignment="center")

with logo_col:
    if LOGO_PATH and LOGO_PATH.exists():
        st.image(str(LOGO_PATH))
    else:
        st.markdown(
            f"<div style='height:54px;display:flex;align-items:center;font-weight:700;color:{DARK};'>DataHackers | State of Data</div>",
            unsafe_allow_html=True,
        )

with title_col:
    st.markdown(
        '<div class="top-header-title">panorama sobre o mercado de trabalho brasileiro na área de dados/TI</div>',
        unsafe_allow_html=True,
    )

with nav_col:
    selected_page = st.radio(
        "Navegação",
        ["🏠 Home", "💰 Salário", "💼 Trabalho"],
        horizontal=True,
        label_visibility="collapsed",
        key="pagina_dashboard",
    )

st.markdown("<hr style='margin: 2px 0 8px 0; border-color: #E5EAE6;'>", unsafe_allow_html=True)

# ============================================================
# CARREGAMENTO E FILTROS COMPACTOS (COM SINCRONIA DO MAPA)
# ============================================================

try:
    bases = load_data(str(FILE), FILE.stat().st_mtime if FILE.exists() else 0)
except Exception as exc:
    st.error(str(exc))
    st.stop()

available_years = [y for y in ["2022", "2023", "2024"] if y in bases]

if "uf_selecionada" not in st.session_state:
    st.session_state["uf_selecionada"] = "Todos"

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

if st.session_state["uf_selecionada"] != "Todos" and st.session_state["uf_selecionada"] not in ufs:
    st.session_state["uf_selecionada"] = "Todos"

uf_options = ["Todos"] + ufs
uf_index = (
    uf_options.index(st.session_state["uf_selecionada"])
    if st.session_state["uf_selecionada"] in uf_options
    else 0
)

with f_state:
    selected_uf = st.selectbox(
        "ESTADO",
        uf_options,
        index=uf_index,
        key="filtro_estado",
    )
    st.session_state["uf_selecionada"] = selected_uf

seniority_clean = clean(all_data["senioridade"]).dropna().unique().tolist()
seniority_default_order = ["Júnior", "Pleno", "Sênior", "Especialista", "Gestor"]
seniorities = [s for s in seniority_default_order if s in seniority_clean] + sorted(
    set(seniority_clean) - set(seniority_default_order)
)

with f_seniority:
    selected_seniority = st.selectbox(
        "SENIORIDADE", ["Todas"] + seniorities, key="filtro_senioridade"
    )

data = all_data.copy()
if selected_region != "Todas":
    data = data[data["Região"] == selected_region]
if selected_uf != "Todos":
    data = data[data["UF"] == selected_uf]
if selected_seniority != "Todas":
    data = data[clean(data["senioridade"]) == selected_seniority]

# ============================================================
# ABA 1: HOME — DADOS DO DATASET
# ============================================================

if selected_page == "🏠 Home":
    col_left, col_right = st.columns([1.0, 1.15], gap="small")

    with col_left:
        # Representação visual com ícone + quantidade de participantes por ano
        year_counts = data["ano"].value_counts().to_dict()
        chips_html = "".join(
            f'<div class="year-chip">{yr}: <b>{year_counts.get(yr, 0):,}</b></div>'.replace(",", ".")
            for yr in years
        )
        st.markdown(
            f"""
            <div class="participants-card">
                <div class="participants-left">
                    <div class="participants-icon">👥</div>
                    <div>
                        <div class="participants-label">Participantes no Recorte</div>
                        <div class="participants-num">{f"{len(data):,}".replace(",", ".")}</div>
                    </div>
                </div>
                <div class="year-chips">{chips_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Gráfico de quantidade de participantes por senioridade
        d_sen_qty = data[["senioridade"]].copy()
        d_sen_qty["Senioridade"] = clean(d_sen_qty["senioridade"]).fillna("Sem nível / N.I.")
        sen_order_qty = ["Júnior", "Pleno", "Sênior", "Sem nível / N.I."]
        sen_qty_tab = (
            d_sen_qty["Senioridade"]
            .value_counts()
            .reindex(sen_order_qty)
            .dropna()
            .reset_index()
        )
        sen_qty_tab.columns = ["Senioridade", "Participantes"]
        sen_qty_tab["Participantes"] = sen_qty_tab["Participantes"].astype(int)

        fig_sen_qty = px.bar(
            sen_qty_tab,
            x="Participantes",
            y="Senioridade",
            orientation="h",
            text="Participantes",
            color="Senioridade",
            color_discrete_map={
                "Júnior": CYAN,
                "Pleno": BLUE,
                "Sênior": GREEN,
                "Sem nível / N.I.": DARK,
            },
            title="Participantes por Senioridade",
            labels={"Participantes": "Quantidade de participantes", "Senioridade": ""},
        )
        fig_sen_qty.update_traces(
            texttemplate="%{x:,}",
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=12.5, color=DARK),
            showlegend=False,
        )
        fig_sen_qty.update_xaxes(
            range=[0, max(sen_qty_tab["Participantes"].max() * 1.18, 10)]
        )
        fig_sen_qty.update_yaxes(autorange="reversed")
        style_fig(fig_sen_qty, height=205, top=34, bottom=26, left=125, right=52)
        st.plotly_chart(fig_sen_qty, use_container_width=True, config={"displayModeBar": False})

        # Pirâmide etária por gênero (maior altura)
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
                title="Pirâmide Etária por Gênero",
                barmode="relative",
                xaxis_title="← Masculino | Feminino →",
                yaxis_title="",
                legend=dict(orientation="h", y=1.14, x=0),
            )
            style_fig(fig_age, height=255, top=46, bottom=28, left=54, right=14)
            st.plotly_chart(fig_age, use_container_width=True, config={"displayModeBar": False})

    with col_right:
        map_header_col, map_btn_col = st.columns([0.76, 0.24], vertical_alignment="center")
        with map_header_col:
            uf_label = (
                f" (Filtro ativo: {selected_uf})"
                if selected_uf != "Todos"
                else " (clique p/ filtrar)"
            )
            st.markdown(
                f"<div style='font-size:15px;font-weight:700;color:{DARK};margin:0 0 2px 4px;'>"
                f"Distribuição Geográfica por UF (%){uf_label}</div>",
                unsafe_allow_html=True,
            )
        with map_btn_col:
            if selected_uf != "Todos":
                if st.button("Limpar UF", key="limpar_uf_mapa", use_container_width=True):
                    st.session_state["uf_selecionada"] = "Todos"
                    st.rerun()

        map_source = (
            all_data if selected_region == "Todas" else all_data[all_data["Região"] == selected_region]
        )
        if selected_seniority != "Todas":
            map_source = map_source[clean(map_source["senioridade"]) == selected_seniority]

        clicked_uf = render_state_map(map_source, active_uf=selected_uf, height=275)
        if clicked_uf is not None and clicked_uf != selected_uf:
            st.session_state["uf_selecionada"] = clicked_uf
            st.rerun()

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
                title="Escolaridade por Ano (%)",
                labels={"ano": "", "Participação (%)": "%"},
            )
            fig_edu.update_xaxes(ticksuffix="%")
            fig_edu.update_yaxes(title="", autorange="reversed")
            style_fig(fig_edu, height=275, top=38, bottom=28, left=190, right=16)
            st.plotly_chart(fig_edu, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# ABA 2: SALÁRIO — HOUVE MELHORA SALARIAL?
# ============================================================

elif selected_page == "💰 Salário":
    d_sal = data[data["salario"].notna()].copy()
    d_sal["Faixa Salarial"] = clean(d_sal["salario"])
    d_sal = d_sal.dropna(subset=["Faixa Salarial"])

    if d_sal.empty:
        st.info("Sem dados salariais para os filtros selecionados.")
        st.stop()

    col_a, col_b = st.columns([1.05, 1.05], gap="small")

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
            title="Faixas Salariais por Ano (%)",
        )
        fig_sal_year.update_traces(
            hovertemplate="Faixa: %{y}<br>Ano: %{x}<br>Participação: %{z:.1f}%<extra></extra>",
            textfont=dict(size=12),
        )
        fig_sal_year.update_xaxes(side="top")
        fig_sal_year.update_layout(coloraxis_colorbar=dict(ticksuffix="%", thickness=11))
        style_fig(fig_sal_year, height=275, top=46, bottom=14, left=195, right=14)
        st.plotly_chart(fig_sal_year, use_container_width=True, config={"displayModeBar": False})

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
                title=f"Variação por Faixa: {y_start} → {y_end} (p.p.)",
            )
            fig_diff.update_traces(
                texttemplate="%{x:+.1f}",
                textposition="outside",
                cliponaxis=False,
                textfont=dict(size=12, color=DARK),
            )
            fig_diff.add_vline(x=0, line_width=1.3, line_color=DARK)
            fig_diff.update_yaxes(title="", autorange="reversed")
            fig_diff.update_xaxes(title="Pontos percentuais (p.p.)")
            fig_diff.update_layout(legend=dict(orientation="h", y=1.15, x=0, title=""))
            style_fig(fig_diff, height=275, top=52, bottom=28, left=195, right=45)
            st.plotly_chart(fig_diff, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Selecione 2 ou mais anos para ver a variação entre edições.")

    col_c, col_d = st.columns([1.05, 1.05], gap="small")

    with col_c:
        d_sen = d_sal.copy()
        d_sen["Senioridade"] = clean(d_sen["senioridade"])
        d_sen = d_sen[d_sen["Senioridade"].isin(["Júnior", "Pleno", "Sênior"])]

        if not d_sen.empty:
            sen_trend = (
                d_sen.groupby(["ano", "Senioridade"])
                .agg(
                    Mediana=("Salário Estimado", "median"),
                    Respondentes=("Salário Estimado", "size"),
                )
                .reset_index()
            )
            fig_sen = px.line(
                sen_trend,
                x="ano",
                y="Mediana",
                color="Senioridade",
                markers=True,
                text="Mediana",
                category_orders={"ano": available_years, "Senioridade": ["Júnior", "Pleno", "Sênior"]},
                color_discrete_map={"Júnior": CYAN, "Pleno": BLUE, "Sênior": GREEN},
                hover_data={"Respondentes": ":,", "Mediana": ":,.0f"},
                title="Mediana Salarial Estimada por Senioridade",
                labels={"ano": "", "Mediana": ""},
            )
            fig_sen.update_traces(
                line=dict(width=3),
                marker=dict(size=9),
                texttemplate="R$ %{y:,.0f}",
                textposition="top center",
                textfont=dict(size=12, color=DARK),
            )
            fig_sen.update_yaxes(tickprefix="R$ ", tickformat=",.0f")
            style_fig(fig_sen, height=275, top=40, bottom=28, left=68, right=18)
            st.plotly_chart(fig_sen, use_container_width=True, config={"displayModeBar": False})

    with col_d:
        d_cargo = d_sal.copy()
        d_cargo["Cargo"] = clean(d_cargo["cargo"])
        d_cargo = d_cargo.dropna(subset=["Cargo"])

        if not d_cargo.empty:
            cargo_tab = (
                d_cargo.groupby("Cargo")
                .agg(
                    Mediana=("Salário Estimado", "median"),
                    Participantes=("Salário Estimado", "size"),
                )
                .query("Participantes >= 10")
                .sort_values("Mediana", ascending=True)
                .tail(8)
                .reset_index()
            )
            if not cargo_tab.empty:
                fig_cargo = go.Figure()
                for _, row in cargo_tab.iterrows():
                    fig_cargo.add_trace(
                        go.Scatter(
                            x=[0, row["Mediana"]],
                            y=[row["Cargo"], row["Cargo"]],
                            mode="lines",
                            line=dict(color=GREEN_LIGHT, width=4),
                            hoverinfo="skip",
                            showlegend=False,
                        )
                    )
                fig_cargo.add_trace(
                    go.Scatter(
                        x=cargo_tab["Mediana"],
                        y=cargo_tab["Cargo"],
                        mode="markers+text",
                        marker=dict(color=GREEN, size=10, line=dict(color=DARK, width=1)),
                        text=cargo_tab["Mediana"].apply(lambda v: f"R$ {v:,.0f}".replace(",", ".")),
                        textposition="middle right",
                        textfont=dict(size=12, color=DARK),
                        customdata=cargo_tab[["Participantes"]].to_numpy(),
                        hovertemplate=(
                            "<b>%{y}</b><br>Mediana estimada: R$ %{x:,.0f}"
                            "<br>Participantes: %{customdata[0]:,}<extra></extra>"
                        ),
                        showlegend=False,
                    )
                )
                fig_cargo.update_layout(
                    title="Mediana Salarial Estimada por Cargo (Top 8)",
                    xaxis_title="",
                    yaxis_title="",
                )
                fig_cargo.update_xaxes(tickprefix="R$ ", tickformat=",.0f", rangemode="tozero")
                style_fig(fig_cargo, height=275, top=40, bottom=28, left=18, right=86)
                st.plotly_chart(fig_cargo, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# ABA 3: TRABALHO — PRESENCIAL VS. HOME OFFICE
# ============================================================

else:
    d_work = data[data["Modelo Atual"].notna()].copy()

    if d_work.empty:
        st.info("Sem registros de modelo de trabalho para os filtros selecionados.")
        st.stop()

    c1, c2 = st.columns([1.0, 1.0], gap="small")

    with c1:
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
            title="Modelos de Trabalho por Ano (%)",
            labels={"ano": "", "Participação (%)": "%"},
        )
        fig_evol.update_traces(
            texttemplate="%{text:.0f}%",
            textposition="inside",
            textfont=dict(size=12, color="#FFFFFF"),
        )
        fig_evol.update_yaxes(range=[0, 100], ticksuffix="%")
        style_fig(fig_evol, height=275, top=38, bottom=28, left=46, right=14)
        st.plotly_chart(fig_evol, use_container_width=True, config={"displayModeBar": False})

    with c2:
        atual_s = d_work["Modelo Atual"].value_counts(normalize=True) * 100
        ideal_s = d_work["Modelo Ideal"].dropna().value_counts(normalize=True) * 100

        comp_df = pd.DataFrame(
            {
                "Modelo": WORK_MODEL_ORDER * 2,
                "Tipo": ["Atual"] * 4 + ["Ideal"] * 4,
                "Participação (%)": [atual_s.get(m, 0) for m in WORK_MODEL_ORDER]
                + [ideal_s.get(m, 0) for m in WORK_MODEL_ORDER],
            }
        )
        fig_ideal = px.bar(
            comp_df,
            x="Modelo",
            y="Participação (%)",
            color="Tipo",
            barmode="group",
            text="Participação (%)",
            color_discrete_map={"Atual": BLUE, "Ideal": GREEN},
            title="Modelo Atual vs. Modelo Ideal (%)",
            labels={"Modelo": "", "Participação (%)": "%"},
        )
        fig_ideal.update_traces(
            texttemplate="%{text:.0f}%",
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=12, color=DARK),
        )
        fig_ideal.update_yaxes(
            range=[0, max(comp_df["Participação (%)"].max() * 1.2, 10)],
            ticksuffix="%",
        )
        fig_ideal.update_layout(legend=dict(orientation="h", y=1.15, x=0, title=""))
        style_fig(fig_ideal, height=275, top=48, bottom=28, left=46, right=14)
        st.plotly_chart(fig_ideal, use_container_width=True, config={"displayModeBar": False})

    c3, c4 = st.columns([1.05, 0.95], gap="small")

    with c3:
        d_wm_sal = d_work[d_work["salario"].notna()].copy()
        d_wm_sal["Faixa Salarial"] = clean(d_wm_sal["salario"])
        d_wm_sal = d_wm_sal.dropna(subset=["Faixa Salarial"])

        if not d_wm_sal.empty:
            ct_sal = pd.crosstab(d_wm_sal["Faixa Salarial"], d_wm_sal["Modelo Atual"])
            cols_present = [m for m in WORK_MODEL_ORDER if m in ct_sal.columns]
            ct_sal = ct_sal.reindex(salary_order(ct_sal.index)).reindex(columns=cols_present)
            ct_sal_pct = ct_sal.div(ct_sal.sum(axis=0), axis=1) * 100

            fig_wm_sal = px.imshow(
                ct_sal_pct,
                text_auto=".1f",
                aspect="auto",
                color_continuous_scale=[[0.0, "#F2F7F4"], [0.45, CYAN], [0.75, BLUE], [1.0, GREEN]],
                labels={"x": "", "y": "", "color": "%"},
                title="Distribuição Salarial por Modelo (%)",
            )
            fig_wm_sal.update_traces(
                hovertemplate="Faixa: %{y}<br>Modelo: %{x}<br>Participação: %{z:.1f}%<extra></extra>",
                textfont=dict(size=12),
            )
            fig_wm_sal.update_xaxes(side="top")
            fig_wm_sal.update_layout(coloraxis_colorbar=dict(ticksuffix="%", thickness=11))
            style_fig(fig_wm_sal, height=275, top=46, bottom=14, left=195, right=14)
            st.plotly_chart(fig_wm_sal, use_container_width=True, config={"displayModeBar": False})

    with c4:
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
                title="Satisfação por Modelo de Trabalho (%)",
                labels={"Modelo Atual": "", "Participação (%)": "%"},
            )
            fig_sat_wm.update_traces(
                texttemplate="%{text:.0f}%",
                textposition="inside",
                textfont=dict(size=12, color="#FFFFFF"),
            )
            fig_sat_wm.update_xaxes(range=[0, 100], ticksuffix="%")
            fig_sat_wm.update_layout(legend=dict(orientation="h", y=1.16, x=0, title="Satisfeito?"))
            style_fig(fig_sat_wm, height=275, top=50, bottom=28, left=135, right=14)
            st.plotly_chart(fig_sat_wm, use_container_width=True, config={"displayModeBar": False})