"""Teste da função de fairness (src.modelagem.fairness).

Caso que já deu errado: um grupo sem nenhum positivo (Particular/Privada) entrava com TPR=0 e inflava o EOD.
Rodar: .venv/bin/python -m pytest tests -q
"""
import numpy as np
import pandas as pd

from src import modelagem


def test_eod_ignora_grupo_sem_positivos(monkeypatch):
    monkeypatch.setattr(modelagem, "GRUPOS", {"g": "Grupo"})
    # A: 10 positivos, 8 detectados (TPR 0,8); B: 10 positivos, 4 detectados (TPR 0,4); C: 30 escolas, 0 positivos
    y = np.r_[[1] * 10 + [0] * 20, [1] * 10 + [0] * 20, [0] * 30]
    p = np.r_[[1] * 8 + [0] * 22, [1] * 4 + [0] * 26, [0] * 30]
    d = pd.DataFrame({"g": ["A"] * 30 + ["B"] * 30 + ["C"] * 30})
    linhas, por_grupo = modelagem.fairness(y, p, d)
    f = linhas.iloc[0]
    assert np.isclose(f.EOD, 0.4)  # 0,8 − 0,4; C (sem positivos) fica fora
    assert f.EOD_lo <= f.EOD <= f.EOD_hi
    assert f.grupos == 3 and set(por_grupo.grupo) == {"A", "B", "C"}
