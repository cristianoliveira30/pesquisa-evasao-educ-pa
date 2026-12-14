"""Funções compartilhadas pelas análises de robustez, mitigação (Fase 2) e governança (Fase 3)."""
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from xgboost import XGBClassifier

from src.config import SEED


def psi(ref, atual, bins=10):
    """Population Stability Index: < 0,10 estável; 0,10–0,25 moderado; > 0,25 deriva forte."""
    ref, atual = ref.dropna(), atual.dropna()
    if ref.nunique() < 3 or len(atual) < 30:
        return np.nan
    cortes = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    cortes[0], cortes[-1] = -np.inf, np.inf
    r = np.histogram(ref, cortes)[0] / len(ref) + 1e-4
    a = np.histogram(atual, cortes)[0] / len(atual) + 1e-4
    return float(((a - r) * np.log(a / r)).sum())


class Float64(ClassifierMixin, BaseEstimator):
    """fairlearn 0.15 + pandas 3 falham com escores float32 do XGBoost; devolve float64."""
    def __init__(self, pipe=None):
        self.pipe = pipe
        self.classes_ = np.array([0, 1])

    def fit(self, *a, **k):
        return self

    def predict_proba(self, X):
        return self.pipe.predict_proba(X).astype("float64")


def xgb(n=400):
    return XGBClassifier(n_estimators=n, max_depth=4, learning_rate=0.05, subsample=.8, colsample_bytree=.8,
                         eval_metric="logloss", n_jobs=-1, random_state=SEED)


def limiares_orcamento(score_v, y_v, g_v, taxa=.25):
    """E5: escolhe um TPR-alvo comum t e, por grupo, o limiar que dá TPR = t na validação;
    t é ajustado por bissecção para que o total sinalizado na validação seja `taxa`."""
    grupos = np.unique(g_v)

    def lim(t):
        out = {}
        for g in grupos:
            sp = np.sort(score_v[(g_v == g) & (y_v == 1)])
            out[g] = sp[int(np.clip(np.floor((1 - t) * len(sp)), 0, len(sp) - 1))] if len(sp) else np.inf
        return out

    lo, hi = 0.0, 1.0
    for _ in range(40):
        t = (lo + hi) / 2
        th = lim(t)
        sel = np.mean([s >= th[g] for s, g in zip(score_v, g_v)])
        lo, hi = (t, hi) if sel < taxa else (lo, t)
    return lim((lo + hi) / 2)
