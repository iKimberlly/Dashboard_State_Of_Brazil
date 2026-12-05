import re
import unicodedata
from pathlib import Path

import pandas as pd
import requests
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Panorama do Mercado de Dados",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ------------------------------------------------------------------
# IDENTIDADE VISUAL
# ------------------------------------------------------------------
GREEN = "#294F25"
GREEN_LIGHT = "#8EAD87"
DARK = "#18313B"
BLUE = "#4386A5"
CYAN = "#79CFF2"
TEAL = "#00A98F"
PURPLE = "#927DB8"
ORANGE = "#F4A261"
GRAY = "#9A9A9A"
PALETTE = [DARK, BLUE, CYAN, TEAL, PURPLE, ORANGE, GRAY]

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
FILE_CANDIDATES = [
    DATA_DIR / "bases_state_of_data.xlsx",
    BASE_DIR / "bases_state_of_data.xlsx",
    BASE_DIR / "State of data 22,23 e 24.xlsx",
]
FILE = next((path for path in FILE_CANDIDATES if path.exists()), FILE_CANDIDATES[0])

ALIASES = {
    "idade": ["Idade", "1.a_idade"],
    "genero": ["Genero", "1.b_genero"],
    "regiao": ["Regiao onde mora", "1.i.2_regiao_onde_mora"],
    "uf": ["uf onde mora", "1.i.1_uf_onde_mora"],
    "estado": ["Estado onde mora", "1.i_estado_onde_mora"],
    "escolaridade": ["Nivel de Ensino", "1.l_nivel_de_ensino"],
    "cargo": ["Cargo Atual", "2.f_cargo_atual"],
    "senioridade": ["Nivel", "2.g_nivel"],
    "salario": ["Faixa salarial", "2.h_faixa_salarial"],
    "experiencia_dados": [
        "Quanto tempo de experiência na área de dados você tem?",
        "2.i_tempo_de_experiencia_em_dados",
    ],
    "satisfacao": ["Você está satisfeito na sua empresa atual?", "2.k_satisfeito_atualmente"],
    "motivo_insatisfacao": [
        "Qual o principal motivo da sua insatisfação com a empresa atual?",
        "2.l_motivo_insatisfacao",
    ],
    "intencao_mudanca": [
        "Você pretende mudar de emprego nos próximos 6 meses?",
        "2.n_planos_de_mudar_de_emprego_6m",
    ],
}

SHEET_NAMES = {
    "2022": ["State_of_data_2022", "State_of_data_2022 - Transforma"],
    "2023": ["State_of_data_BR_2023_Kaggle - ", "State_of_data_BR_2023 - Transfo"],
    "2024": ["Final Dataset - State of Data 2", "State of Data 2024 - Transforma"],
}


def header_name(col):
    value = str(col).strip()
    match = re.match(r"^\(?\s*['\"]?([^,]+)['\"]?\s*,\s*['\"]?(.*?)['\"]?\s*\)?$", value)
    return match.group(2).strip() if match else value


def norm(value):
    value = unicodedata.normalize("NFKD", str(value).strip().lower())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", value)


def salary_order(values):
    def sort_key(value):
        label = norm(value)
        amounts = re.findall(r"\d[\d.]*", str(value))
        if label.startswith("acima"):
            return (1, 0)
        if label.startswith("menos") or label.startswith("abaixo"):
            return (0, 0)
        amount = int(amounts[0].replace(".", "")) if amounts else 0
        return (0, amount)

    return sorted(values, key=sort_key)


@st.cache_data(show_spinner="Carregando as bases State of Data...")
def load_data(file_path, file_mtime):
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Planilha não encontrada: {path}. Coloque o Excel em data/bases_state_of_data.xlsx "
            "ou na mesma pasta do app_state.py."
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
        raw.columns = [header_name(col) for col in raw.columns]
        lookup = {norm(col): col for col in raw.columns}
        out = pd.DataFrame(index=raw.index)

        for field, aliases in ALIASES.items():
            found = next((lookup[norm(alias)] for alias in aliases if norm(alias) in lookup), None)
            if found is None:
                for alias in aliases:
                    key = norm(alias)
                    found = next(
                        (original for normalized, original in lookup.items()
                         if len(key) > 12 and (key in normalized or normalized in key)),
                        None,
                    )
                    if found:
                        break
            out[field] = raw[found] if found else pd.NA

        out["ano"] = year
        bases[year] = out

    if not bases:
        raise ValueError(
            "Não encontrei abas de 2022, 2023 ou 2024 na planilha. "
            f"Abas disponíveis: {', '.join(book.sheet_names)}"
        )
    return bases


def clean(series):
    return series.astype("string").str.strip().replace(
        {"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA}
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
    if value_norm in {"1", "sim", "yes", "true"} or value_norm.startswith("sim"):
        return "Sim"
    if value_norm in {"0", "nao", "no", "false"} or value_norm.startswith("nao"):
        return "Não"
    return str(value).strip()


def style(fig, height=250, top=38, bottom=30):
    fig.update_layout(
        template="plotly_white",
        height=height,
        autosize=True,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial", color="#26332A", size=11),
        margin=dict(l=28, r=22, t=top, b=bottom),
        hoverlabel=dict(bgcolor="white"),
        legend_title_font=dict(size=10),
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E8EEE9", zerolinecolor="#C9D3CB")
    fig.update_yaxes(showgrid=True, gridcolor="#E8EEE9", zerolinecolor="#C9D3CB")
    return fig


@st.cache_data(show_spinner="Carregando mapa do Brasil...")
def load_brazil_geojson():
    url = (
        "https://raw.githubusercontent.com/codeforgermany/click_that_hood/"
        "main/public/data/brazil-states.geojson"
    )
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    geojson = response.json()
    for feature in geojson.get("features", []):
        props = feature.get("properties", {})
        sigla = (
            props.get("sigla") or props.get("SIGLA_UF") or props.get("abbrev")
            or props.get("postal") or ""
        )
        props["UF"] = str(sigla).upper()
    return geojson


def state_map(df, height=355):
    if "uf" not in df.columns:
        st.info("A base não possui a coluna de UF.")
        return

    d = df.copy()
    d["UF"] = clean(d["uf"]).str.upper()
    d = d[d["UF"].str.fullmatch(r"[A-Z]{2}", na=False)]
    if d.empty:
        st.info("Não há UFs identificadas para os filtros selecionados.")
        return

    tab = d.groupby("UF").size().rename("Participantes").reset_index()
    tab["Participação"] = tab["Participantes"] / tab["Participantes"].sum() * 100

    try:
        geojson = load_brazil_geojson()
        fig = px.choropleth(
            tab,
            geojson=geojson,
            locations="UF",
            featureidkey="properties.UF",
            color="Participação",
            hover_name="UF",
            hover_data={
                "Participantes": ":,",
                "Participação": ":.2f",
                "UF": False,
            },
            color_continuous_scale=[[0, "#B8E7F7"], [0.5, BLUE], [1, DARK]],
        )
        fig.update_geos(
            fitbounds="locations",
            visible=False,
            showcountries=True,
            countrycolor="#B9C5BE",
            showland=True,
            landcolor="#F4F7F5",
            showcoastlines=True,
            coastlinecolor="#B9C5BE",
        )
        fig.update_layout(
            height=height,
            margin=dict(l=0, r=0, t=8, b=0),
            paper_bgcolor="white",
            coloraxis_colorbar=dict(title="Participação", ticksuffix="%", thickness=12),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key="mapa_ufs")
    except Exception as exc:
        st.warning("Não foi possível carregar o mapa coroplético. Verifique sua conexão com a internet.")
        st.caption(f"Detalhe técnico: {exc}")


# ------------------------------------------------------------------
# CSS: painel sem barra lateral e com espaçamento compacto
# ------------------------------------------------------------------
st.markdown(
    """
    <style>
    #MainMenu, footer, header {visibility: hidden;}
    section[data-testid="stSidebar"] {display: none;}
    .block-container {padding: .55rem 1.0rem .35rem 1.0rem; max-width: 100%;}
    .main-banner {
        background: #294F25; color: white; padding: 12px 20px;
        border-radius: 12px; font-size: 23px; font-weight: 750;
        margin: 2px 0 5px 0;
    }
    [data-testid="stCaptionContainer"] {margin-bottom: 3px;}
    [data-testid="stMetric"] {
        background: white; border: 1px solid #D8E0D6;
        padding: 9px 13px; border-radius: 11px;
    }
    [data-testid="stMetricLabel"] {color: #526052 !important;}
    [data-testid="stMetricValue"] {
        color: #253329 !important; font-size: 27px !important; font-weight: 750;
    }
    div[data-testid="stSelectbox"] label,
    div[data-testid="stMultiSelect"] label {
        font-weight: 650; color: #294F25; font-size: 11px;
    }
    div[data-testid="stRadio"] {margin: 12px 0 14px;}
    div[data-testid="stRadio"] div[role="radiogroup"] {
        display: flex; width: 100%; margin: 0 auto; gap: 22px;
        flex-wrap: wrap; justify-content: center; padding: 0 8px;
        border: 0; border-bottom: 1px solid #DCE5DA;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label {
        padding: 11px 17px 10px; border: 0; border-bottom: 3px solid transparent;
        border-radius: 0; margin: 0; background: transparent; color: #667268;
        font-weight: 600; transition: background .15s ease, color .15s ease, border-color .15s ease;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label[data-baseweb="radio"] input[type="radio"] {
        display: none !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label[data-baseweb="radio"] [data-checked] {
        display: none !important;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label:hover {
        background: #F6F8F5; color: #294F25;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) {
        background: transparent; border-bottom-color: #294F25; color: #294F25;
        font-weight: 750;
    }
    div[data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked) * {color: #294F25 !important;}
    div[data-testid="stPlotlyChart"] {margin-bottom: -12px;}
    h2, h3 {padding-top: 0 !important; margin-top: .35rem !important;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="main-banner">Panorama do Mercado de Trabalho na Área de Dados</div>',
    unsafe_allow_html=True,
)
st.caption(
    "Pesquisas State of Data Brasil — 2022, 2023 e 2024 | "
    "Explore os gráficos passando o mouse e usando os filtros."
)

try:
    bases = load_data(str(FILE), FILE.stat().st_mtime if FILE.exists() else 0)
except Exception as exc:
    st.error(str(exc))
    st.stop()

available_years = [year for year in ["2022", "2023", "2024"] if year in bases]

# Navegação horizontal no topo; filtros em uma coluna à esquerda.
selected_page = st.radio(
    "NAVEGAÇÃO",
    ["🏠 Início", "💰 Mercado", "💼 Trabalho"],
    horizontal=True,
    label_visibility="collapsed",
    key="pagina_dashboard",
)

st.markdown(
    "<div style='border-bottom:1px solid #DDE4DD; margin: -5px 0 12px 0;'></div>",
    unsafe_allow_html=True,
)

filters_col, dashboard_col = st.columns([0.19, 0.81], gap="large")

with filters_col:
    st.markdown("#### Filtros")
    years = st.multiselect(
        "ANO DA PESQUISA",
        available_years,
        default=available_years,
        key="filtro_anos",
    )

    if not years:
        st.warning("Selecione pelo menos um ano para visualizar o painel.")
        st.stop()

    all_data = pd.concat([bases[year] for year in years], ignore_index=True)
    all_data["Região"] = all_data["regiao"].apply(region_name)
    all_data["UF"] = clean(all_data["uf"]).str.upper()

    region_order = ["Norte", "Nordeste", "Centro-oeste", "Sudeste", "Sul"]
    regions = [
        region for region in region_order
        if region in all_data["Região"].dropna().unique()
    ]
    selected_region = st.selectbox(
        "REGIÃO",
        ["Todas"] + regions,
        key="filtro_regiao",
    )

    # Ao selecionar uma região, a lista de estados é atualizada para essa região.
    state_source = (
        all_data if selected_region == "Todas"
        else all_data[all_data["Região"] == selected_region]
    )
    ufs = sorted(state_source["UF"].dropna().unique().tolist())
    selected_uf = st.selectbox(
        "ESTADO",
        ["Todos"] + ufs,
        key="filtro_estado",
    )

    filtered_data = all_data.copy()
    if selected_region != "Todas":
        filtered_data = filtered_data[filtered_data["Região"] == selected_region]
    if selected_uf != "Todos":
        filtered_data = filtered_data[filtered_data["UF"] == selected_uf]
    data = filtered_data.copy()

    st.metric("Participantes", f"{len(data):,}".replace(",", "."))

with dashboard_col:
    # INÍCIO: pirâmide e formação à esquerda; mapa à direita
    # ------------------------------------------------------------------
    if selected_page == "🏠 Início":
        left_col, map_col = st.columns([1.02, 1.18], gap="medium")

        with left_col:
            st.markdown("**Pirâmide etária por gênero**")
            age = data[["idade", "genero"]].copy()
            age["Idade"] = pd.to_numeric(
                clean(age["idade"]).str.extract(r"(\d{2})")[0], errors="coerce"
            )
            age = age[age["Idade"].between(18, 100)].copy()
            age["Faixa etária"] = pd.cut(
                age["Idade"],
                [17, 22, 27, 32, 37, 42, 47, 52, 57, 62, 67, 100],
                labels=["18–22", "23–27", "28–32", "33–37", "38–42", "43–47", "48–52", "53–57", "58–62", "63–67", "68+"],
            )
            age["Gênero"] = age["genero"].apply(gender_name)
            age = age[age["Gênero"].isin(["Masculino", "Feminino"])]

            if not age.empty:
                age_table = (
                    age.groupby(["Faixa etária", "Gênero"], observed=False)
                    .size().rename("Participantes").reset_index()
                )
                fig = go.Figure()
                for gender_label, color, sign in [
                    ("Masculino", DARK, -1),
                    ("Feminino", BLUE, 1),
                ]:
                    part = age_table[age_table["Gênero"] == gender_label].copy()
                    part["Valor"] = part["Participantes"] * sign
                    fig.add_trace(
                        go.Bar(
                            y=part["Faixa etária"].astype(str),
                            x=part["Valor"],
                            name=gender_label,
                            orientation="h",
                            marker_color=color,
                            customdata=part["Participantes"],
                            hovertemplate=(
                                f"Faixa etária: %{{y}}<br>Gênero: {gender_label}"
                                "<br>Participantes: %{customdata:,}<extra></extra>"
                            ),
                        )
                    )
                fig.update_layout(
                    barmode="relative",
                    width=460,
                    height=230,
                    xaxis_title="Masculino ← Participantes → Feminino",
                    yaxis_title="Faixa etária",
                    legend=dict(orientation="h", y=1.02, x=0, font=dict(size=9)),
                    margin=dict(l=8, r=8, t=22, b=30),
                )
                fig.update_xaxes(tickformat="~s")
                st.plotly_chart(
                    fig,
                    use_container_width=False,
                    config={"displayModeBar": False},
                    key="piramide_etaria",
                )
            else:
                st.info("Sem dados de idade e gênero nesta seleção.")

            st.markdown("**Formação acadêmica dos participantes — comparação entre anos**")
            education = data[["ano", "escolaridade"]].copy()
            education["Escolaridade"] = clean(education["escolaridade"])
            education = education.dropna(subset=["Escolaridade"])

            if not education.empty:
                edu_table = education.groupby(["ano", "Escolaridade"]).size().reset_index(name="Participantes")
                edu_table["Participação"] = (
                    edu_table["Participantes"]
                    / edu_table.groupby("ano")["Participantes"].transform("sum") * 100
                )
                edu_order = (
                    edu_table.groupby("Escolaridade")["Participantes"]
                    .sum().sort_values(ascending=False).index.tolist()
                )
                fig = px.bar(
                    edu_table,
                    x="Participação",
                    y="Escolaridade",
                    color="ano",
                    barmode="group",
                    category_orders={"ano": available_years, "Escolaridade": edu_order},
                    color_discrete_map={"2022": GREEN_LIGHT, "2023": BLUE, "2024": DARK},
                    hover_data={"Participantes": ":,", "Participação": ":.1f"},
                    labels={"ano": "Ano", "Escolaridade": "Nível de escolaridade"},
                )
                fig.update_xaxes(title="Participação (%)", ticksuffix="%")
                fig.update_yaxes(title="Nível de escolaridade", autorange="reversed")
                style(fig, height=max(260, 42 * len(edu_order)), top=8, bottom=35)
                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key="formacao_barras_horizontais",
                )
            else:
                st.info("Não há respostas de escolaridade para os filtros selecionados.")

        with map_col:
            st.markdown("**Distribuição geográfica dos profissionais por estado**")
            state_map(data, height=465)

    # ------------------------------------------------------------------
    # MERCADO: salários, senioridade, cargos e experiência
    # ------------------------------------------------------------------
    elif selected_page == "💰 Mercado":
        st.subheader("Salários, cargos e experiência profissional")
        col_a, col_b = st.columns(2, gap="medium")

        with col_a:
            d = data[["ano", "salario"]].copy()
            d["Faixa salarial"] = clean(d["salario"])
            d = d.dropna(subset=["Faixa salarial"])
            if not d.empty:
                salary_table = pd.crosstab(d["Faixa salarial"], d["ano"])
                salary_table = salary_table.reindex(salary_order(salary_table.index))
                salary_pct = salary_table.div(salary_table.sum(axis=0), axis=1) * 100
                fig = px.imshow(
                    salary_pct,
                    text_auto=".1f",
                    aspect="auto",
                    color_continuous_scale=[[0, "#F2F6F2"], [0.55, GREEN_LIGHT], [1, DARK]],
                    labels={"x": "Ano", "y": "Faixa salarial", "color": "Participação (%)"},
                    title="Distribuição das faixas salariais por ano (%)",
                )
                fig.update_traces(
                    hovertemplate="Faixa salarial: %{y}<br>Ano: %{x}<br>Participação: %{z:.1f}%<extra></extra>"
                )
                fig.update_xaxes(side="top")
                fig.update_layout(coloraxis_colorbar=dict(title="Participação", ticksuffix="%", thickness=12))
                style(fig, max(340, 30 * len(salary_pct)), top=45, bottom=15)
                fig.update_layout(margin=dict(l=175, r=22, t=45, b=15))
                st.plotly_chart(fig, use_container_width=True, key="salario_ano")
            else:
                st.info("Sem dados salariais para os filtros selecionados.")

        with col_b:
            d = data[["senioridade", "salario"]].copy()
            d["Senioridade"] = clean(d["senioridade"])
            d["Faixa salarial"] = clean(d["salario"])
            d = d.dropna(subset=["Senioridade", "Faixa salarial"])
            if not d.empty:
                seniority_order = [
                    level for level in ["Júnior", "Pleno", "Sênior", "Especialista", "Gestor"]
                    if level in d["Senioridade"].unique()
                ]
                seniority_order += sorted(set(d["Senioridade"]) - set(seniority_order))
                table = pd.crosstab(d["Faixa salarial"], d["Senioridade"])
                table = table.reindex(salary_order(table.index)).reindex(columns=seniority_order)
                pct = table.div(table.sum(axis=0), axis=1) * 100
                fig = px.imshow(
                    pct,
                    text_auto=".1f",
                    aspect="auto",
                    color_continuous_scale=[[0, "#F2F6F2"], [0.55, GREEN_LIGHT], [1, DARK]],
                    labels={"x": "Senioridade", "y": "Faixa salarial", "color": "Participação (%)"},
                    title="Distribuição salarial dentro de cada nível (%)",
                )
                fig.update_traces(
                    hovertemplate="Faixa salarial: %{y}<br>Senioridade: %{x}<br>Participação: %{z:.1f}%<extra></extra>"
                )
                fig.update_xaxes(side="top")
                fig.update_layout(coloraxis_colorbar=dict(title="Participação", ticksuffix="%", thickness=12))
                style(fig, max(340, 30 * len(pct)), top=45, bottom=15)
                fig.update_layout(margin=dict(l=175, r=22, t=45, b=15))
                st.plotly_chart(fig, use_container_width=True, key="heatmap_salario_senioridade")

        st.caption(
            "As respostas salariais são faixas categóricas. O painel compara faixas e proporções, "
            "sem calcular média ou mediana como se fossem valores exatos."
        )

        col_a, col_b = st.columns(2, gap="medium")
        with col_a:
            d = clean(data["cargo"]).dropna()
            if not d.empty:
                tab = d.value_counts().head(12).sort_values(ascending=True).reset_index()
                tab.columns = ["Cargo", "Participantes"]
                tab["Participação"] = tab["Participantes"] / len(d) * 100
                fig = px.bar(
                    tab,
                    x="Participantes",
                    y="Cargo",
                    orientation="h",
                    text="Participantes",
                    title="Cargos mais frequentes",
                    color_discrete_sequence=[BLUE],
                    hover_data={"Participantes": ":,", "Participação": ":.1f"},
                )
                fig.update_traces(texttemplate="%{x:,}", textposition="outside", cliponaxis=False)
                fig.update_layout(xaxis_title="Participantes", yaxis_title="Cargo")
                style(fig, 390)
                fig.update_layout(margin=dict(l=28, r=48, t=38, b=30))
                st.plotly_chart(fig, use_container_width=True, key="cargos")

        with col_b:
            d = data[["ano", "experiencia_dados", "senioridade"]].copy()
            d["Experiência"] = clean(d["experiencia_dados"]).replace(
                {"Não tenho experiência na área de dados": "Não tenho experiência"}
            )
            d["Senioridade"] = clean(d["senioridade"])
            d = d.dropna(subset=["Experiência", "Senioridade"])
            if not d.empty:
                tab = d.groupby(["ano", "Experiência", "Senioridade"]).size().reset_index(name="Participantes")
                tab["Participação"] = (
                    tab["Participantes"]
                    / tab.groupby(["ano", "Experiência"])["Participantes"].transform("sum") * 100
                )
                fig = px.bar(
                    tab,
                    x="Experiência",
                    y="Participação",
                    color="Senioridade",
                    barmode="stack",
                    facet_col="ano",
                    hover_data={"Participantes": ":,", "Participação": ":.1f"},
                    title="Senioridade por tempo de experiência",
                    color_discrete_map={"Júnior": CYAN, "Pleno": BLUE, "Sênior": DARK},
                )
                fig.update_yaxes(range=[0, 100], ticksuffix="%")
                fig.update_xaxes(title="Tempo de experiência", tickangle=-25)
                fig.for_each_annotation(lambda annotation: annotation.update(text=annotation.text.replace("ano=", "Ano ")))
                fig.update_layout(legend_title_text="Senioridade")
                style(fig, 390, bottom=80)
                st.plotly_chart(fig, use_container_width=True, key="experiencia_senioridade")

    # ------------------------------------------------------------------
    # TRABALHO: satisfação, intenção de mudança e motivos de insatisfação
    # ------------------------------------------------------------------
    else:  # 💼 Trabalho
        st.subheader("Satisfação e permanência no mercado de trabalho")
        col_a, col_b = st.columns(2, gap="medium")

        with col_a:
            d = data[["ano", "satisfacao"]].copy()
            d["Satisfação"] = d["satisfacao"].apply(yes_no)
            d = d.dropna(subset=["Satisfação"])
            if not d.empty:
                tab = d.groupby(["ano", "Satisfação"]).size().reset_index(name="Participantes")
                tab["Participação"] = (
                    tab["Participantes"] / tab.groupby("ano")["Participantes"].transform("sum") * 100
                )
                fig = px.bar(
                    tab,
                    x="Participação",
                    y="ano",
                    color="Satisfação",
                    barmode="stack",
                    orientation="h",
                    hover_data={"Participantes": ":,", "Participação": ":.1f"},
                    title="Satisfação profissional por ano",
                    color_discrete_map={"Sim": TEAL, "Não": ORANGE},
                )
                fig.update_xaxes(range=[0, 100], ticksuffix="%", title="Participação dos participantes")
                fig.update_yaxes(title="Ano", categoryorder="array", categoryarray=available_years)
                fig.update_layout(legend_title_text="Satisfação", bargap=0.3)
                style(fig, 330)
                st.plotly_chart(fig, use_container_width=True, key="satisfacao")

        with col_b:
            d = data[["ano", "intencao_mudanca"]].copy()
            d["Intenção de mudança"] = clean(d["intencao_mudanca"])
            d = d.dropna(subset=["Intenção de mudança"])
            if not d.empty:
                tab = d.groupby(["ano", "Intenção de mudança"]).size().reset_index(name="Participantes")
                tab["Participação"] = (
                    tab["Participantes"] / tab.groupby("ano")["Participantes"].transform("sum") * 100
                )
                fig = px.bar(
                    tab,
                    x="Participação",
                    y="ano",
                    color="Intenção de mudança",
                    barmode="stack",
                    orientation="h",
                    hover_data={"Participantes": ":,", "Participação": ":.1f"},
                    title="Intenção de mudança de emprego",
                    color_discrete_sequence=[DARK, BLUE, CYAN, ORANGE],
                )
                fig.update_xaxes(range=[0, 100], ticksuffix="%", title="Participação dos participantes")
                fig.update_yaxes(title="Ano", categoryorder="array", categoryarray=available_years)
                fig.update_layout(legend_title_text="Intenção de mudança", bargap=0.3)
                style(fig, 330)
                st.plotly_chart(fig, use_container_width=True, key="intencao_mudanca")

        d = data[["ano", "motivo_insatisfacao"]].copy()
        d["Motivo"] = clean(d["motivo_insatisfacao"])
        d = d.dropna(subset=["Motivo"])
        if not d.empty:
            counts = d.groupby(["ano", "Motivo"]).size().rename("Menções").reset_index()
            counts["Participação"] = (
                counts["Menções"] / counts.groupby("ano")["Menções"].transform("sum") * 100
            )
            top_motives = counts.groupby("Motivo")["Menções"].sum().nlargest(8).index
            tab = counts[counts["Motivo"].isin(top_motives)]
            fig = px.bar(
                tab,
                x="Participação",
                y="Motivo",
                color="ano",
                barmode="group",
                orientation="h",
                category_orders={"ano": available_years, "Motivo": list(top_motives)},
                hover_data={"Menções": ":,", "Participação": ":.1f"},
                title="Principais motivos de insatisfação por ano",
                color_discrete_sequence=PALETTE,
            )
            fig.update_xaxes(title="Participação nas respostas (%)", ticksuffix="%")
            fig.update_yaxes(title="Motivo", autorange="reversed")
            fig.update_layout(legend_title_text="Ano")
            style(fig, 440, bottom=35)
            fig.update_layout(margin=dict(l=160, r=22, t=38, b=35))
            st.plotly_chart(fig, use_container_width=True, key="motivos_insatisfacao")
            st.caption(
                "Os motivos são comparados conforme os rótulos registrados em cada edição. "
                "Quando a pergunta ou as opções mudam, a comparação deve ser interpretada com cautela."
            )

    st.divider()
    st.caption(
        "Fonte: pesquisas State of Data Brasil 2022, 2023 e 2024. "
        "Os gráficos são interativos: passe o mouse para ver detalhes e clique nas legendas para ocultar séries."
    )
