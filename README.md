# 📊 Painel Interativo — Panorama do Mercado de Trabalho na Área de Dados no Brasil

## Sobre o projeto

O **Painel Interativo do Mercado de Trabalho na Área de Dados** é um projeto desenvolvido em Python e Streamlit para explorar e analisar informações das pesquisas *State of Data Brasil* dos anos de 2022, 2023 e 2024.

O objetivo é apresentar, por meio de visualizações interativas, um panorama do perfil dos profissionais de dados no Brasil, permitindo investigar características demográficas, formação acadêmica, remuneração, experiência profissional e condições de trabalho.

O painel permite que o usuário explore os dados, aplique filtros e compare diferentes períodos e regiões do país.

## Funcionalidades

- **Visão geral:** análise do perfil dos participantes, distribuição geográfica, gênero, idade, escolaridade e senioridade.
- **Remuneração:** comparação de faixas salariais, variações entre os anos, salários estimados por cargo e situação profissional.
- **Condições de trabalho:** análise dos modelos remoto, híbrido e presencial, satisfação profissional e motivos de insatisfação.
- **Filtros interativos:** seleção de ano, região, estado e senioridade.
- **Comparação geográfica:** seleção de estados para investigar diferenças na participação dos profissionais.
- **Gráficos interativos:** exploração de informações por meio de gráficos com detalhes ao passar o mouse e controles de seleção.

## Tecnologias utilizadas

- Python
- Streamlit
- Pandas
- Plotly
- NumPy
- OpenPyXL

## Instalação e execução

### 1. Pré-requisitos

- Python 3.10 ou superior
- Git
- Visual Studio Code (opcional)

### 2. Clone o repositório

```bash
git clone https://github.com/iKimberlly/Dashboard_State_Of_Brazil.git
```

Entre na pasta do projeto:

```bash
cd Dashboard_State_Of_Brazil
```

### 3. Crie um ambiente virtual

```bash
python -m venv venv
```

### 4. Ative o ambiente virtual

No Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Instale as dependências

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 6. Execute o painel

```bash
streamlit run app_state2.py
```

Após executar o comando, o Streamlit disponibilizará o endereço local para acessar o painel pelo navegador.

## Estrutura do projeto

```text
Dashboard_State_Of_Brazil/
│
├── .streamlit/
│   └── config.toml
│
├── dados/
│   └── bases e arquivos utilizados pelo projeto
│
├── app_state2.py
├── requirements.txt
├── README.md
└── Logo DataHackers em PNG.png
```

## Fonte dos dados

Os dados utilizados neste projeto são provenientes das pesquisas **State of Data Brasil**, referentes às edições de 2022, 2023 e 2024.

As informações são utilizadas para fins de exploração, análise e visualização de dados sobre o mercado de trabalho brasileiro na área de Dados e Tecnologia.

## Objetivo acadêmico e profissional

O projeto demonstra a aplicação de técnicas de análise e visualização de dados, construção de dashboards interativos e desenvolvimento de aplicações com Python.

Além de apresentar indicadores, a proposta é transformar dados em informações visuais que facilitem a identificação de padrões, diferenças e mudanças no mercado de trabalho ao longo dos anos.

---

Desenvolvido com Python e Streamlit.
