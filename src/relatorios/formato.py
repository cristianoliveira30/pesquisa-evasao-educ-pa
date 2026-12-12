"""Formatação pt-BR de quantidades nos relatórios: '1.234 (12,3%)'."""
import pandas as pd


def milhar(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def n_pct(n, total, casas=1) -> str:
    """'1.234 (12,3%)'. Sem total (0/NaN) devolve só o número."""
    if pd.isna(n):
        return "–"
    if not total or pd.isna(total):
        return milhar(n)
    pct = f"{100 * n / total:.{casas}f}".replace(".", ",")
    return f"{milhar(n)} ({pct}%)"


def colunas_pct(df: pd.DataFrame, cols, total=None) -> pd.DataFrame:
    """Aplica n_pct às colunas: % sobre `total` (série/escalar) ou sobre a soma da própria coluna."""
    out = df.copy()
    for c in cols:
        base = total if total is not None else df[c].sum()
        out[c] = [n_pct(v, b) for v, b in zip(df[c], base if isinstance(base, pd.Series) else [base] * len(df))]
    return out
