"""Regra de decisão do protocolo (src.governanca.decisao)."""
import pandas as pd

from src.governanca import decisao


def _m(cores):
    return pd.DataFrame([dict(etapa="EM", rede="Estadual", ano=2023, portao=p, valor=0, cor=c) for p, c in cores.items()])


BASE = {"G1 desempenho (AUC)": "verde", "G2 deriva (PSI máx. do histórico)": "verde",
        "G3 equidade (EOD rural × urbana)": "verde", "G4 grupos sem avaliação estatística": "verde",
        "G6 mudança normativa": "verde"}


def test_mudanca_normativa_suspende_mesmo_com_tudo_verde():
    d = decisao(_m({**BASE, "G6 mudança normativa": "vermelho"})).iloc[0]
    assert d.antes_do_uso == "SUSPENDER"


def test_equidade_vermelha_pede_mitigacao_so_depois():
    d = decisao(_m({**BASE, "G3 equidade (EOD rural × urbana)": "vermelho"})).iloc[0]
    assert d.antes_do_uso == "Usar" and d.auditoria_posterior == "aplicar mitigação"
