"""Configurações globais do projeto (caminhos, semente, recorte)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_INTERIM = ROOT / "data" / "interim"
DATA_PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
TABLES = ROOT / "reports" / "tables"

SEED = 42
UF = "PA"          # recorte inicial: Pará
CO_UF = 15         # código IBGE do Pará

# Janela temporal: features em t, desfecho (abandono) em t+1
ANOS = list(range(2015, 2025))  # 2015–2024 (2024 = último desfecho disponível)

# Versões do experimento (anos = ano do DESFECHO t+1; features em t):
#   V1: só anos "normais"; V2: + regime novo (2023–24); V3: + pandemia (2020–21), completa.
# Períodos atípicos são sempre sinalizados no painel (colunas periodo, flag_pandemia, flag_regime_novo).
ANOS_NORMAIS = [2016, 2017, 2018, 2019, 2022]
ANOS_PANDEMIA = [2020, 2021]      # aulas presenciais suspensas no PA de mar/2020 a ago/2021
ANOS_REGIME_NOVO = [2023, 2024]   # progressão continuada na rede estadual do PA
ANOS_DESFECHO = {
    "V1_normal": ANOS_NORMAIS,
    "V2_com_regime_novo": sorted(ANOS_NORMAIS + ANOS_REGIME_NOVO),
    "V3_completa": sorted(ANOS_NORMAIS + ANOS_REGIME_NOVO + ANOS_PANDEMIA),
}
ROTULO_PRIVADA = "Particular/Privada"  # INEP: 'Particular' (2015) -> 'Privada' (2016+)
