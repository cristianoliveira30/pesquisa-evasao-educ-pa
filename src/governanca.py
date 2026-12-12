"""Fase 3: monitor de governança. Aplica os critérios (portões) do protocolo a um ano de uso do modelo.

Uso: python -m src.governanca [anos...]     (padrão: 2019 2022 2023 2024)
Saída: reports/tables/08_monitor.csv (um semáforo por portão × etapa × rede × ano)

Simula o uso real: para o ano t, o modelo é treinado só com anos NORMAIS anteriores (como no relatório 05),
aplicado ao ano t e verificado contra os portões de docs/governanca/protocolo_governanca.md.
Os limites estão em PORTOES: alterá-los é uma decisão de governança e deve ser registrada.
"""
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src import modelagem as M
from src.config import TABLES
from src.relatorios.r05_robustez_riscos import psi

NORMAIS = [2016, 2017, 2018, 2019, 2022]
REDES = ["Estadual", "Municipal"]
HIST = {"EF-AF": ["t_aband_af", "t_reprov_af", "t_tdi_af"], "EM": ["t_aband_em", "t_reprov_em", "t_tdi_em"]}

# Limites dos portões: (verde até, amarelo até); acima = vermelho. Para AUC a escala é invertida.
PORTOES = {
    "G1 desempenho (AUC)": (0.75, 0.65),           # verde >= 0,75; amarelo >= 0,65; vermelho < 0,65
    "G2 deriva (PSI máx. do histórico)": (0.10, 0.25),
    "G3 equidade (EOD rural × urbana)": (0.10, 0.20),
    "G5 orçamento (% sinalizadas)": (0.03, 0.06),  # desvio absoluto em relação a 25%
}
MIN_POSITIVOS = 5   # G4: abaixo disso o grupo não tem avaliação estatística
MIN_ESCOLAS = 30    # recorte etapa × rede com menos escolas não é avaliado

# G6: registro de mudanças normativas que alteram o significado do desfecho (atualizar a cada ciclo).
MUDANCAS = [
    {"etapa": "EM", "rede": "Estadual", "desde": 2023,
     "o que": "Progressão continuada na rede estadual (SEDUC-PA, 2023): reprovação só no 3º ano do EM"},
    {"etapa": "EF-AF", "rede": "Estadual", "desde": 2023,
     "o que": "Progressão continuada na rede estadual (SEDUC-PA, 2023): ciclos no EF-AF"},
]


def cor(valor, limites, inverso=False):
    if pd.isna(valor):
        return "cinza"
    v, a = limites
    if inverso:
        return "verde" if valor >= v else "amarelo" if valor >= a else "vermelho"
    return "verde" if valor <= v else "amarelo" if valor <= a else "vermelho"


def eod_localizacao(y, p, loc):
    t = pd.DataFrame({"y": y, "p": p, "g": loc})
    tpr = t[t.y == 1].groupby("g").p.agg(["mean", "size"])
    ok = tpr[tpr["size"] >= MIN_POSITIVOS]["mean"]
    return (ok.max() - ok.min() if len(ok) == 2 else np.nan), tpr["size"].to_dict()


def monitorar(base, etapa, ano):
    d = M.rotular(base, etapa)
    tr = d[d.ano_desfecho.isin([a for a in NORMAIS if a < ano])]
    ref = d[d.ano_desfecho.isin([2016, 2017, 2018])]
    te = d[d.ano_desfecho == ano].copy()
    pipe = M.pipeline(M.modelos()["XGBoost"], False).fit(tr, tr.alvo)
    te["score"] = pipe.predict_proba(te)[:, 1]
    te["pred"] = M.decidir(te.score.values, te.ano_desfecho)
    linhas = []
    for rede in REDES:
        s = te[te.dependencia == rede]
        if len(s) < MIN_ESCOLAS or s.alvo.nunique() < 2:
            linhas.append(dict(etapa=etapa, rede=rede, ano=ano, portao="—", valor=np.nan, cor="cinza",
                               nota=f"{len(s)} escolas: recorte pequeno demais para avaliar"))
            continue
        r_ref = ref[ref.dependencia == rede]
        auc = roc_auc_score(s.alvo, s.score)
        psi_max = max(psi(r_ref[v], s[v]) for v in HIST[etapa])
        eod, npos = eod_localizacao(s.alvo.values, s.pred.values, s.localizacao.values)
        sel = s.pred.mean()
        pequenos = [g for g, n in npos.items() if n < MIN_POSITIVOS]
        for g in s.loc_diferenciada.unique():
            if g != "Nenhuma" and s[(s.loc_diferenciada == g)].alvo.sum() < MIN_POSITIVOS:
                pequenos.append(g)
        mud = [m for m in MUDANCAS if m["etapa"] == etapa and m["rede"] == rede and ano >= m["desde"]]
        base_l = dict(etapa=etapa, rede=rede, ano=ano)
        linhas += [
            {**base_l, "portao": "G1 desempenho (AUC)", "valor": auc,
             "cor": cor(auc, PORTOES["G1 desempenho (AUC)"], inverso=True), "nota": ""},
            {**base_l, "portao": "G2 deriva (PSI máx. do histórico)", "valor": psi_max,
             "cor": cor(psi_max, PORTOES["G2 deriva (PSI máx. do histórico)"]), "nota": ""},
            {**base_l, "portao": "G3 equidade (EOD rural × urbana)", "valor": eod,
             "cor": cor(eod, PORTOES["G3 equidade (EOD rural × urbana)"]),
             "nota": "" if not pd.isna(eod) else "um dos grupos tem < 5 escolas de alto risco"},
            {**base_l, "portao": "G4 grupos sem avaliação estatística", "valor": len(pequenos),
             "cor": "amarelo" if pequenos else "verde", "nota": ", ".join(sorted(set(pequenos)))},
            {**base_l, "portao": "Info: % sinalizadas na rede", "valor": sel, "cor": "info", "nota": ""},
            {**base_l, "portao": "G6 mudança normativa", "valor": len(mud),
             "cor": "vermelho" if mud else "verde", "nota": "; ".join(m["o que"] for m in mud)},
        ]
    sel = te.pred.mean()  # G5 é da etapa inteira: o orçamento de 25% é global, não por rede
    linhas.append(dict(etapa=etapa, rede="Todas", ano=ano, portao="G5 orçamento (% sinalizadas)", valor=sel,
                       cor=cor(abs(sel - .25), PORTOES["G5 orçamento (% sinalizadas)"]), nota=""))
    return linhas


EX_ANTE = ["G2 deriva (PSI máx. do histórico)", "G4 grupos sem avaliação estatística", "G6 mudança normativa"]
EX_POST = ["G1 desempenho (AUC)", "G3 equidade (EOD rural × urbana)"]


def decisao(m):
    """Regra do protocolo em dois momentos.
    Antes do uso (ex ante; o desfecho do ano ainda não existe): G6 vermelho -> SUSPENDER; G2 vermelho ->
    usar só com revisão humana de cada caso e auditoria prioritária; G4 amarelo -> grupos listados com avaliação
    qualitativa. Depois do uso (ex post, quando o desfecho sai): G1 vermelho -> suspender no ciclo seguinte e
    re-treinar; G3 vermelho -> aplicar mitigação no ciclo seguinte."""
    out = []
    for (et, rede, ano), s in m[m.rede != "Todas"].groupby(["etapa", "rede", "ano"]):
        c = s.set_index("portao").cor
        if (c == "cinza").all():
            antes = depois = "Não avaliável (recorte pequeno)"
        else:
            antes = ("SUSPENDER" if c.get("G6 mudança normativa") == "vermelho" else
                     "Usar com revisão caso a caso" if c.get("G2 deriva (PSI máx. do histórico)") == "vermelho" else
                     "Usar com revisão reforçada" if (c[EX_ANTE] == "amarelo").any() else "Usar")
            acoes = []
            if c.get("G1 desempenho (AUC)") == "vermelho":
                acoes.append("re-treinar/suspender")
            if c.get("G3 equidade (EOD rural × urbana)") == "vermelho":
                acoes.append("aplicar mitigação")
            if not acoes and (c[EX_POST] == "amarelo").any():
                acoes.append("investigar")
            depois = ", ".join(acoes) or "manter"
        out.append(dict(etapa=et, rede=rede, ano=ano, antes_do_uso=antes, auditoria_posterior=depois))
    return pd.DataFrame(out)


def main(anos):
    base = M.carregar()
    m = pd.DataFrame([l for et in M.ETAPAS for a in anos for l in monitorar(base, et, a)])
    m.to_csv(TABLES / "08_monitor.csv", index=False)
    dec = decisao(m)
    dec.to_csv(TABLES / "08_decisoes.csv", index=False)
    for col in ["antes_do_uso", "auditoria_posterior"]:
        print(col)
        print(dec.pivot_table(index=["etapa", "rede"], columns="ano", values=col, aggfunc="first").to_string())
    return m, dec


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [2019, 2022, 2023, 2024])
