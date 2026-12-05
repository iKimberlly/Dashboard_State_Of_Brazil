import re
import unicodedata
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="Panorama do Mercado de Dados | State of Data Brasil",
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
GRAY_BORDER = "#D8E2DC"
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


def is_high_salary(faixa):
    val = estimate_salary_midpoint(faixa)
    if val is None:
        return None
    return val > 8000.0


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
        out["Acima de 8k"] = out["salario"].apply(is_high_salary)
        bases[year] = out

    if not bases:
        raise ValueError(
            f"Não encontrei abas válidas de 2022, 2023 ou 2024. Abas disponíveis: {', '.join(book.sheet_names)}"
        )

    return bases


# ============================================================
# ESTILO PADRÃO DOS GRÁFICOS PLOTLY
# ============================================================


def style_fig(fig, height=340, top=44, bottom=36, left=28, right=22):
    fig.update_layout(
        template="plotly_white",
        height=height,
        autosize=True,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", color=DARK, size=12),
        title=dict(font=dict(size=15, color=DARK), x=0.01, xanchor="left"),
        margin=dict(l=left, r=right, t=top, b=bottom),
        hoverlabel=dict(bgcolor="white", font_size=12, font_color=DARK),
        legend=dict(
            font=dict(size=11, color=DARK),
            title_font=dict(size=11, color=DARK),
        ),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E8EFE9", zerolinecolor="#C9D3CB")
    fig.update_yaxes(showgrid=True, gridcolor="#E8EFE9", zerolinecolor="#C9D3CB")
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


def render_state_map(df, height=430):
    d = df[df["UF"].str.fullmatch(r"[A-Z]{2}", na=False)].copy()
    if d.empty:
        st.info("Não há estados identificados para os filtros selecionados.")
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
            margin=dict(l=0, r=0, t=10, b=0),
            paper_bgcolor="white",
            coloraxis_colorbar=dict(
                title="Participação",
                ticksuffix="%",
                thickness=12,
                len=0.75,
            ),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    except Exception:
        top_uf = tab.sort_values("Participantes", ascending=True).tail(12)
        fig = px.bar(
            top_uf,
            x="Participantes",
            y="UF",
            orientation="h",
            text="Participação (%)",
            color_discrete_sequence=[BLUE],
        )
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        style_fig(fig, height=height, top=20, bottom=30, left=30, right=45)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# CSS CUSTOMIZADO (VISUAL LIMPO, MODERNO E AUTOEXPLICATIVO)
# ============================================================

st.markdown(
    f"""
    <style>
    #MainMenu, footer, header {{
        visibility: hidden;
    }}
    section[data-testid="stSidebar"] {{
        display: none;
    }}
    .block-container {{
        padding: 0.75rem 1.4rem 1.2rem 1.4rem;
        max-width: 100%;
        background-color: #FFFFFF;
    }}

    /* Banner superior */
    .hero-banner {{
        background: linear-gradient(135deg, {DARK} 0%, {GREEN} 100%);
        color: #FFFFFF;
        min-height: 76px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        padding: 12px 22px;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(24, 49, 59, 0.12);
    }}
    .hero-title {{
        font-size: clamp(18px, 1.45vw, 24px);
        font-weight: 700;
        line-height: 1.2;
        margin: 0;
    }}
    .hero-subtitle {{
        font-size: 12.5px;
        color: {CYAN};
        margin-top: 3px;
        font-weight: 400;
    }}

    /* Logo alinhada */
    [data-testid="stImage"] {{
        display: flex;
        align-items: center;
        justify-content: center;
        background: {DARK};
        border-radius: 12px;
        padding: 6px 10px;
        min-height: 76px;
    }}
    [data-testid="stImage"] img {{
        max-height: 62px !important;
        object-fit: contain !important;
    }}

    /* Navegação por abas em estilo pílula/aba */
    div[data-testid="stRadio"] {{
        display: flex;
        align-items: center;
        justify-content: flex-end;
        min-height: 76px;
    }}
    div[data-testid="stRadio"] [role="radiogroup"] {{
        display: flex;
        flex-direction: row;
        gap: 6px;
        background: {BG_SOFT};
        padding: 6px;
        border-radius: 12px;
        border: 1px solid {GRAY_BORDER};
    }}
    div[data-testid="stRadio"] [role="radiogroup"] > label {{
        padding: 10px 16px !important;
        margin: 0 !important;
        border-radius: 9px !important;
        background: transparent !important;
        color: {DARK} !important;
        cursor: pointer !important;
        transition: all 0.15s ease;
    }}
    div[data-testid="stRadio"] [role="radiogroup"] > label > div:first-child,
    div[data-testid="stRadio"] [role="radiogroup"] > label input,
    div[data-testid="stRadio"] [role="radiogroup"] > label svg {{
        display: none !important;
    }}
    div[data-testid="stRadio"] [role="radiogroup"] > label:has(input:checked) {{
        background: {GREEN} !important;
        color: #FFFFFF !important;
        box-shadow: 0 2px 6px rgba(41, 79, 37, 0.25);
    }}
    div[data-testid="stRadio"] [role="radiogroup"] > label:hover:not(:has(input:checked)) {{
        background: #E2ECE5 !important;
    }}
    div[data-testid="stRadio"] [role="radiogroup"] > label p {{
        font-size: 15px !important;
        font-weight: 700 !important;
        margin: 0 !important;
    }}

    /* Cards de KPI */
    [data-testid="stMetric"] {{
        background: {BG_SOFT};
        border: 1px solid {GRAY_BORDER};
        border-left: 4px solid {GREEN};
        padding: 10px 14px;
        border-radius: 10px;
    }}
    [data-testid="stMetricLabel"] {{
        color: {DARK} !important;
        font-weight: 600 !important;
        font-size: 12px !important;
    }}
    [data-testid="stMetricValue"] {{
        color: {GREEN} !important;
        font-size: 24px !important;
        font-weight: 750 !important;
    }}

    /* Caixa explicativa da aba */
    .question-box {{
        background: {BG_SOFT};
        border-left: 4px solid {BLUE};
        border-top: 1px solid {GRAY_BORDER};
        border-right: 1px solid {GRAY_BORDER};
        border-bottom: 1px solid {GRAY_BORDER};
        padding: 10px 16px;
        border-radius: 8px;
        margin-bottom: 14px;
        color: {DARK};
        font-size: 13.5px;
    }}
    .question-box strong {{
        color: {GREEN};
    }}

    /* Rótulos dos filtros */
    div[data-testid="stSelectbox"] label,
    div[data-testid="stMultiSelect"] label {{
        font-weight: 700 !important;
        color: {DARK} !important;
        font-size: 11.5px !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# CABEÇALHO: LOGO + TÍTULO + NAVEGAÇÃO
# ============================================================

logo_col, title_col, nav_col = st.columns([0.22, 0.45, 0.33], gap="small", vertical_alignment="center")

with logo_col:
    if LOGO_PATH and LOGO_PATH.exists():
        st.image(str(LOGO_PATH), use_container_width=True)
    else:
        st.markdown(f"**Data Hackers | State of Data Brasil**")

with title_col:
    st.markdown(
        """
        <div class="hero-banner">
            <div class="hero-title">Panorama do Mercado de Dados no Brasil</div>
            <div class="hero-subtitle">Análise longitudinal (2022–2024) • Perfil, Evolução Salarial e Modelos de Trabalho</div>
        </div>
        """,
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

# ============================================================
# CARREGAMENTO E FILTROS GLOBAIS
# ============================================================

try:
    bases = load_data(str(FILE), FILE.stat().st_mtime if FILE.exists() else 0)
except Exception as exc:
    st.error(str(exc))
    st.stop()

available_years = [y for y in ["2022", "2023", "2024"] if y in bases]

f_year, f_region, f_state, f_seniority, f_kpi = st.columns(
    [1.35, 0.95, 0.85, 1.0, 0.85], gap="small", vertical_alignment="bottom"
)

with f_year:
    years = st.multiselect(
        "EDIÇÃO DA PESQUISA (ANO)",
        available_years,
        default=available_years,
        key="filtro_anos",
    )

if not years:
    st.warning("Selecione pelo menos um ano para visualizar os dados.")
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
    selected_uf = st.selectbox("ESTADO (UF)", ["Todos"] + ufs, key="filtro_estado")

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

with f_kpi:
    st.metric("Amostra Filtrada (n)", f"{len(data):,}".replace(",", "."))

st.markdown("<hr style='margin: 8px 0 12px 0; border-color: #E2EAE4;'>", unsafe_allow_html=True)

# ============================================================
# ABA 1: HOME — DADOS DO DATASET
# ============================================================

if selected_page == "🏠 Home":
    st.markdown(
        """
        <div class="question-box">
            <strong>Objetivo da aba Home:</strong> Apresentar a composição do <em>dataset</em> State of Data Brasil (2022–2024),
            mostrando o volume de respondentes, distribuição geográfica, perfil etário/de gênero e formação acadêmica.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # KPIs descritivos do dataset
    k1, k2, k3, k4 = st.columns(4, gap="small")

    n_total = len(data)
    pct_sudeste = (
        (data["Região"] == "Sudeste").mean() * 100 if n_total > 0 else 0
    )
    pct_pos = (
        clean(data["escolaridade"])
        .isin(["Pós-graduação", "Mestrado", "Doutorado ou Phd"])
        .mean()
        * 100
        if n_total > 0
        else 0
    )
    pct_mulheres = (
        (data["Gênero"] == "Feminino").mean() * 100 if n_total > 0 else 0
    )

    k1.metric("Respondentes na Seleção", f"{n_total:,}".replace(",", "."))
    k2.metric("Concentração no Sudeste", f"{pct_sudeste:.1f}%".replace(".", ","))
    k3.metric("Com Pós / Mestrado / Doutorado", f"{pct_pos:.1f}%".replace(".", ","))
    k4.metric("Participação Feminina", f"{pct_mulheres:.1f}%".replace(".", ","))

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    col_left, col_right = st.columns([1.05, 1.15], gap="medium")

    with col_left:
        # Gráfico 1: Respondentes por edição e senioridade
        st.markdown("#### Volume de Respondentes por Edição e Senioridade")
        d_vol = data[["ano", "senioridade"]].copy()
        d_vol["Senioridade"] = clean(d_vol["senioridade"]).fillna("Não informado / Sem nível")
        vol_tab = d_vol.groupby(["ano", "Senioridade"]).size().reset_index(name="Participantes")

        fig_vol = px.bar(
            vol_tab,
            x="ano",
            y="Participantes",
            color="Senioridade",
            barmode="stack",
            text_auto=True,
            color_discrete_sequence=[DARK, BLUE, GREEN, CYAN, GREEN_LIGHT],
            labels={"ano": "Ano da Pesquisa", "Participantes": "Nº de Respondentes"},
        )
        fig_vol.update_traces(textfont_size=11)
        style_fig(fig_vol, height=270, top=16, bottom=32)
        st.plotly_chart(fig_vol, use_container_width=True, config={"displayModeBar": False})

        # Gráfico 2: Pirâmide etária por gênero
        st.markdown("#### Pirâmide Etária por Gênero")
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
                barmode="relative",
                xaxis_title="← Masculino | Participantes | Feminino →",
                yaxis_title="Faixa Etária",
                legend=dict(orientation="h", y=1.12, x=0),
            )
            style_fig(fig_age, height=270, top=28, bottom=34)
            st.plotly_chart(fig_age, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Sem dados de idade e gênero para o recorte atual.")

    with col_right:
        # Gráfico 3: Mapa do Brasil
        st.markdown("#### Distribuição Geográfica por Estado (UF)")
        render_state_map(data, height=300)

        # Gráfico 4: Formação acadêmica
        st.markdown("#### Nível de Escolaridade (%) por Edição")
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
                labels={"ano": "Ano"},
            )
            fig_edu.update_xaxes(ticksuffix="%")
            fig_edu.update_yaxes(title="", autorange="reversed")
            style_fig(fig_edu, height=255, top=12, bottom=32)
            st.plotly_chart(fig_edu, use_container_width=True, config={"displayModeBar": False})


# ============================================================
# ABA 2: SALÁRIO — HOUVE MELHORA SALARIAL?
# ============================================================

elif selected_page == "💰 Salário":
    st.markdown(
        """
        <div class="question-box">
            <strong>Pergunta da aba Salário:</strong> <em>Houve melhora salarial entre 2022 e 2024?</em>
            Os gráficos abaixo comparam a proporção de profissionais em cada faixa salarial ao longo dos anos,
            a variação em pontos percentuais (p.p.) entre edições e o comportamento por senioridade e cargo.
        </div>
        """,
        unsafe_allow_html=True,
    )

    d_sal = data[data["salario"].notna()].copy()
    d_sal["Faixa Salarial"] = clean(d_sal["salario"])
    d_sal = d_sal.dropna(subset=["Faixa Salarial"])

    if d_sal.empty:
        st.info("Não há dados salariais disponíveis para os filtros selecionados.")
        st.stop()

    # KPIs de evolução salarial por ano selecionado
    kpi_cols = st.columns(len(years) + 1, gap="small")
    for idx, yr in enumerate(years):
        sub_y = d_sal[d_sal["ano"] == yr]
        pct_8k = sub_y["Acima de 8k"].mean() * 100 if not sub_y.empty else 0
        med_est = sub_y["Salário Estimado"].median() if not sub_y.empty else 0
        kpi_cols[idx].metric(
            f"Acima de R$ 8 mil ({yr})",
            f"{pct_8k:.1f}%".replace(".", ","),
            delta=f"Mediana est.: R$ {med_est:,.0f}".replace(",", "."),
            delta_color="off",
        )

    # Variação entre primeiro e último ano selecionado
    if len(years) >= 2:
        y_ini, y_fim = years[0], years[-1]
        p_ini = d_sal[d_sal["ano"] == y_ini]["Acima de 8k"].mean() * 100
        p_fim = d_sal[d_sal["ano"] == y_fim]["Acima de 8k"].mean() * 100
        diff_pp = p_fim - p_ini
        kpi_cols[-1].metric(
            f"Variação > R$ 8k ({y_ini} → {y_fim})",
            f"{diff_pp:+.1f} p.p.".replace(".", ","),
            delta="Melhora na proporção" if diff_pp > 0 else "Recuo na proporção",
            delta_color="normal" if diff_pp >= 0 else "inverse",
        )
    else:
        kpi_cols[-1].metric(
            "Respondentes c/ Salário",
            f"{len(d_sal):,}".replace(",", "."),
        )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    col_a, col_b = st.columns([1.05, 1.05], gap="medium")

    # Gráfico 1: Heatmap de distribuição das faixas salariais por ano
    with col_a:
        sal_tab = pd.crosstab(d_sal["Faixa Salarial"], d_sal["ano"])
        sal_tab = sal_tab.reindex(salary_order(sal_tab.index))
        sal_pct = sal_tab.div(sal_tab.sum(axis=0), axis=1) * 100

        fig_sal_year = px.imshow(
            sal_pct,
            text_auto=".1f",
            aspect="auto",
            color_continuous_scale=[[0.0, "#F2F7F4"], [0.45, CYAN], [0.75, BLUE], [1.0, DARK]],
            labels={"x": "Ano", "y": "Faixa Salarial", "color": "Participação (%)"},
            title="Distribuição das Faixas Salariais por Ano (%)",
        )
        fig_sal_year.update_traces(
            hovertemplate="Faixa: %{y}<br>Ano: %{x}<br>Participação: %{z:.1f}%<extra></extra>"
        )
        fig_sal_year.update_xaxes(side="top")
        fig_sal_year.update_layout(
            coloraxis_colorbar=dict(title="%", ticksuffix="%", thickness=12)
        )
        style_fig(fig_sal_year, height=400, top=55, bottom=20, left=180, right=20)
        st.plotly_chart(fig_sal_year, use_container_width=True, config={"displayModeBar": False})

    # Gráfico 2: Variação em pontos percentuais (p.p.) entre anos (Diverging Bar)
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
                lambda v: f"Cresceu em {y_end}" if v >= 0 else f"Reduziu em {y_end}"
            )

            fig_diff = px.bar(
                diff_df,
                x="Variação (p.p.)",
                y="Faixa Salarial",
                orientation="h",
                color="Direção",
                text="Variação (p.p.)",
                color_discrete_map={
                    f"Cresceu em {y_end}": GREEN,
                    f"Reduziu em {y_end}": CYAN,
                },
                title=f"Deslocamento entre Faixas: {y_start} vs. {y_end} (em p.p.)",
            )
            fig_diff.update_traces(
                texttemplate="%{x:+.1f} p.p.",
                textposition="outside",
                cliponaxis=False,
            )
            fig_diff.add_vline(x=0, line_width=1.5, line_color=DARK)
            fig_diff.update_yaxes(title="", autorange="reversed")
            fig_diff.update_xaxes(title="Diferença em Pontos Percentuais (p.p.)")
            fig_diff.update_layout(legend=dict(orientation="h", y=1.08, x=0, title=""))
            style_fig(fig_diff, height=400, top=65, bottom=35, left=180, right=55)
            st.plotly_chart(fig_diff, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Selecione 2 ou mais anos no filtro superior para visualizar a variação entre edições.")

    col_c, col_d = st.columns([1.05, 1.05], gap="medium")

    # Gráfico 3: Evolução da remuneração mediana estimada por Senioridade e Ano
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
                title="Evolução da Remuneração Mediana Estimada por Senioridade",
                labels={"ano": "Ano", "Mediana": "Mediana Estimada (R$)"},
            )
            fig_sen.update_traces(
                line=dict(width=3),
                marker=dict(size=9),
                texttemplate="R$ %{y:,.0f}",
                textposition="top center",
            )
            fig_sen.update_yaxes(tickprefix="R$ ", tickformat=",.0f")
            style_fig(fig_sen, height=360, top=48, bottom=35)
            st.plotly_chart(fig_sen, use_container_width=True, config={"displayModeBar": False})

    # Gráfico 4: Remuneração mediana estimada por Cargo (Top 10)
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
                .query("Participantes >= 15")
                .sort_values("Mediana", ascending=True)
                .tail(10)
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
                        marker=dict(color=GREEN, size=11, line=dict(color=DARK, width=1)),
                        text=cargo_tab["Mediana"].apply(lambda v: f"R$ {v:,.0f}".replace(",", ".")),
                        textposition="middle right",
                        customdata=cargo_tab[["Participantes"]].to_numpy(),
                        hovertemplate=(
                            "<b>%{y}</b><br>Mediana estimada: R$ %{x:,.0f}"
                            "<br>Participantes: %{customdata[0]:,}<extra></extra>"
                        ),
                        showlegend=False,
                    )
                )
                fig_cargo.update_layout(
                    title="Remuneração Mediana Estimada por Cargo (Top 10)",
                    xaxis_title="Salário Mediano Estimado (R$)",
                    yaxis_title="",
                )
                fig_cargo.update_xaxes(tickprefix="R$ ", tickformat=",.0f", rangemode="tozero")
                style_fig(fig_cargo, height=360, top=48, bottom=35, left=20, right=85)
                st.plotly_chart(fig_cargo, use_container_width=True, config={"displayModeBar": False})

    st.caption(
        "Nota metodológica: No State of Data Brasil, os salários são coletados em faixas categóricas. "
        "As proporções são exatas; os valores em reais representam pontos médios estimados das faixas para comparação."
    )


# ============================================================
# ABA 3: TRABALHO — PRESENCIAL VS. HOME OFFICE (HÁ VANTAGEM?)
# ============================================================

else:
    st.markdown(
        """
        <div class="question-box">
            <strong>Pergunta da aba Trabalho:</strong> <em>Trabalhar presencial ou em home office traz vantagem ou não?</em>
            Comparamos os regimes de trabalho (100% Remoto, Híbrido e 100% Presencial) sob três dimensões:
            <strong>preferência dos profissionais</strong>, <strong>remuneração</strong> e <strong>satisfação/retenção</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    d_work = data[data["Modelo Atual"].notna()].copy()

    if d_work.empty:
        st.info("Não há registros de modelo de trabalho para os filtros selecionados.")
        st.stop()

    # KPIs comparativos: 100% Remoto vs. 100% Presencial
    remoto = d_work[d_work["Modelo Atual"] == "100% Remoto"]
    presencial = d_work[d_work["Modelo Atual"] == "100% Presencial"]

    sat_remoto = (remoto["Satisfação"] == "Sim").mean() * 100 if not remoto.empty else 0
    sat_pres = (presencial["Satisfação"] == "Sim").mean() * 100 if not presencial.empty else 0

    sal_remoto = remoto["Salário Estimado"].median() if not remoto.empty else 0
    sal_pres = presencial["Salário Estimado"].median() if not presencial.empty else 0

    pct_remoto_atual = (d_work["Modelo Atual"] == "100% Remoto").mean() * 100
    pct_remoto_ideal = (
        (d_work["Modelo Ideal"] == "100% Remoto").mean() * 100
        if d_work["Modelo Ideal"].notna().any()
        else 0
    )

    k1, k2, k3, k4 = st.columns(4, gap="small")
    k1.metric(
        "Satisfação: 100% Remoto",
        f"{sat_remoto:.1f}%".replace(".", ","),
        delta=f"{sat_remoto - sat_pres:+.1f} p.p. vs. Presencial".replace(".", ","),
    )
    k2.metric(
        "Satisfação: 100% Presencial",
        f"{sat_pres:.1f}%".replace(".", ","),
    )
    k3.metric(
        "Mediana Est.: 100% Remoto",
        f"R$ {sal_remoto:,.0f}".replace(",", "."),
        delta=f"Presencial: R$ {sal_pres:,.0f}".replace(",", "."),
        delta_color="off",
    )
    k4.metric(
        "Desejam 100% Remoto (Ideal)",
        f"{pct_remoto_ideal:.1f}%".replace(".", ","),
        delta=f"Hoje em 100% Remoto: {pct_remoto_atual:.1f}%".replace(".", ","),
        delta_color="off",
    )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # Linha 1: Evolução do modelo atual + Atual vs. Ideal
    c1, c2 = st.columns([1.0, 1.0], gap="medium")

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
            title="Evolução do Modelo de Trabalho Atual (2022–2024)",
            labels={"ano": "Ano"},
        )
        fig_evol.update_traces(texttemplate="%{text:.1f}%", textposition="inside")
        fig_evol.update_yaxes(range=[0, 100], ticksuffix="%")
        style_fig(fig_evol, height=340, top=48, bottom=32)
        st.plotly_chart(fig_evol, use_container_width=True, config={"displayModeBar": False})

    with c2:
        atual_s = d_work["Modelo Atual"].value_counts(normalize=True) * 100
        ideal_s = d_work["Modelo Ideal"].dropna().value_counts(normalize=True) * 100

        comp_df = pd.DataFrame(
            {
                "Modelo": WORK_MODEL_ORDER * 2,
                "Tipo": ["Modelo Atual"] * 4 + ["Modelo Ideal Desejado"] * 4,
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
            color_discrete_map={
                "Modelo Atual": BLUE,
                "Modelo Ideal Desejado": GREEN,
            },
            title="Realidade vs. Preferência: Modelo Atual vs. Modelo Ideal",
            labels={"Modelo": ""},
        )
        fig_ideal.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
        fig_ideal.update_yaxes(range=[0, max(comp_df["Participação (%)"].max() * 1.18, 10)], ticksuffix="%")
        fig_ideal.update_layout(legend=dict(orientation="h", y=1.1, x=0, title=""))
        style_fig(fig_ideal, height=340, top=55, bottom=32)
        st.plotly_chart(fig_ideal, use_container_width=True, config={"displayModeBar": False})

    # Linha 2: Vantagem Financeira (Salário por Modelo) + Vantagem em Bem-Estar (Satisfação & Retenção)
    c3, c4 = st.columns([1.05, 0.95], gap="medium")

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
                labels={"x": "Modelo de Trabalho", "y": "Faixa Salarial", "color": "% no Modelo"},
                title="Vantagem Financeira? Distribuição Salarial por Modelo (%)",
            )
            fig_wm_sal.update_traces(
                hovertemplate="Faixa: %{y}<br>Modelo: %{x}<br>Participação: %{z:.1f}%<extra></extra>"
            )
            fig_wm_sal.update_xaxes(side="top")
            fig_wm_sal.update_layout(
                coloraxis_colorbar=dict(title="%", ticksuffix="%", thickness=12)
            )
            style_fig(fig_wm_sal, height=390, top=55, bottom=20, left=180, right=20)
            st.plotly_chart(fig_wm_sal, use_container_width=True, config={"displayModeBar": False})

    with c4:
        # Taxa de satisfação por modelo de trabalho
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
                title="Satisfação na Empresa Atual por Modelo (%)",
                labels={"Modelo Atual": ""},
            )
            fig_sat_wm.update_traces(texttemplate="%{text:.1f}%", textposition="inside")
            fig_sat_wm.update_xaxes(range=[0, 100], ticksuffix="%")
            fig_sat_wm.update_layout(legend=dict(orientation="h", y=1.12, x=0, title="Satisfeito?"))
            style_fig(fig_sat_wm, height=190, top=50, bottom=25)
            st.plotly_chart(fig_sat_wm, use_container_width=True, config={"displayModeBar": False})

        # Intenção de mudança em 6 meses por modelo de trabalho
        d_int_wm = d_work[d_work["Intenção"].notna()].copy()
        if not d_int_wm.empty:
            int_tab = (
                d_int_wm.groupby(["Modelo Atual", "Intenção"])
                .size()
                .reset_index(name="Participantes")
            )
            int_tab["Participação (%)"] = (
                int_tab["Participantes"]
                / int_tab.groupby("Modelo Atual")["Participantes"].transform("sum")
                * 100
            )
            fig_int_wm = px.bar(
                int_tab,
                x="Participação (%)",
                y="Modelo Atual",
                color="Intenção",
                barmode="stack",
                orientation="h",
                text="Participação (%)",
                category_orders={
                    "Modelo Atual": WORK_MODEL_ORDER,
                    "Intenção": [
                        "Não pretende mudar",
                        "Aberto a oportunidades",
                        "Buscando ativamente",
                    ],
                },
                color_discrete_map={
                    "Não pretende mudar": BLUE,
                    "Aberto a oportunidades": GREEN_LIGHT,
                    "Buscando ativamente": DARK,
                },
                title="Intenção de Mudar de Emprego em 6 Meses por Modelo (%)",
                labels={"Modelo Atual": ""},
            )
            fig_int_wm.update_traces(texttemplate="%{text:.1f}%", textposition="inside")
            fig_int_wm.update_xaxes(range=[0, 100], ticksuffix="%")
            fig_int_wm.update_layout(legend=dict(orientation="h", y=1.15, x=0, title=""))
            style_fig(fig_int_wm, height=190, top=52, bottom=25)
            st.plotly_chart(fig_int_wm, use_container_width=True, config={"displayModeBar": False})

    # Linha 3: Principais motivos de insatisfação entre Presencial vs. Remoto
    d_mot = d_work[
        d_work["motivo_insatisfacao"].notna()
        & d_work["Modelo Atual"].isin(["100% Remoto", "100% Presencial"])
    ].copy()

    if not d_mot.empty:
        # Como a coluna pode conter múltiplos motivos separados por vírgula, contabiliza cada menção
        exploded = (
            d_mot.assign(
                Motivo=clean(d_mot["motivo_insatisfacao"]).str.split(r",\s*")
            )
            .explode("Motivo")
            .dropna(subset=["Motivo"])
        )
        exploded["Motivo"] = exploded["Motivo"].str.strip()
        exploded = exploded[exploded["Motivo"] != ""]

        mot_counts = (
            exploded.groupby(["Modelo Atual", "Motivo"])
            .size()
            .rename("Menções")
            .reset_index()
        )
        tot_by_model = d_mot.groupby("Modelo Atual").size().rename("Total_Insatisfeitos")
        mot_counts = mot_counts.merge(tot_by_model, on="Modelo Atual")
        mot_counts["% dos Insatisfeitos"] = (
            mot_counts["Menções"] / mot_counts["Total_Insatisfeitos"] * 100
        )

        top_motives = (
            mot_counts.groupby("Motivo")["Menções"].sum().nlargest(7).index.tolist()
        )
        mot_plot = mot_counts[mot_counts["Motivo"].isin(top_motives)]

        fig_mot = px.bar(
            mot_plot,
            x="% dos Insatisfeitos",
            y="Motivo",
            color="Modelo Atual",
            barmode="group",
            orientation="h",
            text="% dos Insatisfeitos",
            category_orders={"Motivo": top_motives},
            color_discrete_map={
                "100% Remoto": GREEN,
                "100% Presencial": DARK,
            },
            title="Principais Motivos de Insatisfação: 100% Remoto vs. 100% Presencial (% entre insatisfeitos)",
            labels={"Motivo": ""},
        )
        fig_mot.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
        fig_mot.update_xaxes(
            ticksuffix="%",
            range=[0, max(mot_plot["% dos Insatisfeitos"].max() * 1.18, 10)],
        )
        fig_mot.update_yaxes(autorange="reversed")
        fig_mot.update_layout(legend=dict(orientation="h", y=1.1, x=0, title=""))
        style_fig(fig_mot, height=340, top=52, bottom=30, left=260, right=50)
        st.plotly_chart(fig_mot, use_container_width=True, config={"displayModeBar": False})

    st.caption(
        "Dica de análise (Mestrado): Use o filtro de Senioridade no topo para verificar se a vantagem salarial "
        "do trabalho remoto permanece dentro de um mesmo nível (ex.: apenas Pleno ou Sênior) ou se reflete maior concentração de cargos seniores."
    )

# ============================================================
# RODAPÉ
# ============================================================

st.markdown("<hr style='margin: 12px 0 6px 0; border-color: #E2EAE4;'>", unsafe_allow_html=True)
st.caption(
    "Fonte: Pesquisa State of Data Brasil (2022, 2023 e 2024) — Data Hackers. "
    "Painel interativo desenvolvido em Python com Streamlit e Plotly."
)