import numpy as np
import pandas as pd

from src.mitigacao import psi


def test_psi():
    rng = np.random.default_rng(0)
    ref = pd.Series(rng.normal(0, 1, 2000))
    assert psi(ref, pd.Series(rng.normal(0, 1, 2000))) < 0.10       # mesma distribuição: estável
    assert psi(ref, pd.Series(rng.normal(1.5, 1, 2000))) > 0.25     # deslocada: deriva forte (G2 vermelho)
    assert np.isnan(psi(ref, pd.Series(rng.normal(0, 1, 20))))      # < 30 escolas: não avalia
    assert np.isnan(psi(pd.Series([1.0, 2.0] * 50), ref))           # referência com < 3 valores distintos
