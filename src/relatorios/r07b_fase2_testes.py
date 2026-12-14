"""Relatório 07b (Fase 2, testes complementares).

Uso: python -m src.relatorios.r07b_fase2_testes   (depois do r07)
Dois testes que o relatório 07 deixou em aberto:
  A. Limiares recalculados a cada ano. No r07, E5 fixou limiares de escore em 2018 e o orçamento escorregou
     (23% em 2019, 17% em 2022). Aqui E5q guarda da validação só a FRAÇÃO a sinalizar em cada grupo
     (que iguala o TPR com total de 25%) e aplica essa fração dentro de cada grupo no ano corrente.
     Avaliado em 2019, 2022, 2023 e 2024, junto com E0 (base) e E1 (reponderação).
  B. Mitigação interseccional: grupos localização × localização diferenciada (Urbana; Rural sem localização
     diferenciada; Rural em assentamento; Rural em terra indígena; Rural quilombola). Compara proteger só
     localização com proteger o cruzamento, medindo o EOD nos grupos cruzados.
Modelo e protocolo iguais ao r07 (XGBoost, treino 2016–17, validação 2018). Só EF-AF: no EM os grupos
diferenciados têm menos de 20 escolas por ano.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src import modelagem as M
from src.config import FIGURES, ROOT, TABLES
from src.relatorios.formato import milhar, n_pct
from src.relatorios.pdf import Relatorio
from src.mitigacao import limiares_orcamento, xgb
from src.relatorios.r07_fase2_mitigacao import TREINO, VALID

SAIDA = ROOT / "reports" / "pdf" / "07b_fase2_testes.pdf"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
f2 = lambda x: "–" if pd.isna(x) else f"{x:.2f}".replace(".", ",")
ANOS = [2019, 2022, 2023, 2024]
MIN_POS = 5  # TPR só em grupos com pelo menos 5 escolas de alto risco


def cruzado(d):
    ld = d.loc_diferenciada.replace({"Comunidade tradicional (2023+)": "Nenhuma", "Não informado": "Nenhuma"})
    return np.where(d.localizacao == "Urbana", "Urbana",
                    "Rural · " + ld.map({"Nenhuma": "sem dif.", "Assentamento": "assentamento",
                                         "Terra indígena": "terra indígena", "Quilombola": "quilombola"}).fillna("sem dif."))


def reponderar(d, col):
    pg = d[col].value_counts(normalize=True)
    py = d.alvo.value_counts(normalize=True)
    pgy = d.groupby([col, "alvo"]).size() / len(d)
    return np.array([pg[g] * py[y] / pgy[(g, y)] for g, y in zip(d[col], d.alvo)])


def fracoes(score_v, y_v, g_v, taxa=.25):
    """Fração de cada grupo a sinalizar que iguala o TPR na validação com total = taxa."""
    th = limiares_orcamento(score_v, y_v, g_v, taxa)
    return {g: float(np.mean(score_v[g_v == g] >= th[g])) for g in np.unique(g_v)}


def por_fracao(score, anos, grupos, fr):
    s = pd.DataFrame({"s": score, "a": np.asarray(anos), "g": np.asarray(grupos)})
    s["q"] = s.g.map(fr).fillna(.25)
    corte = s.groupby(["a", "g"]).apply(lambda x: x.s.quantile(1 - x.q.iloc[0]), include_groups=False)
    return (s.s > s.set_index(["a", "g"]).index.map(corte)).astype(int).values


def medir(y, p, g):
    """TPR, FPR e seleção por grupo; EOD só entre grupos com >= MIN_POS positivos."""
    t = pd.DataFrame({"y": y, "p": p, "g": g})
    out = t.groupby("g").apply(lambda x: pd.Series({
        "n": len(x), "positivos": int(x.y.sum()), "sinalizadas": x.p.mean(),
        "TPR": x.p[x.y == 1].mean() if x.y.sum() >= MIN_POS else np.nan,
        "FPR": x.p[x.y == 0].mean()}), include_groups=False)
    tpr = out.TPR.dropna()
    return out, (tpr.max() - tpr.min() if len(tpr) > 1 else np.nan)


def main():
    base = M.carregar()
    d = M.rotular(base, "EF-AF")
    d["cruz"] = cruzado(d)
    tr, va = d[d.ano_desfecho.isin(TREINO)], d[d.ano_desfecho.isin(VALID)]
    te = d[d.ano_desfecho.isin(ANOS)]
    y, anos = te.alvo.values, te.ano_desfecho

    p0 = M.pipeline(xgb(), False).fit(tr, tr.alvo)
    s0, sv = p0.predict_proba(te)[:, 1], p0.predict_proba(va)[:, 1]
    p1 = M.pipeline(xgb(), False).fit(tr, tr.alvo, mod__sample_weight=reponderar(tr, "localizacao"))
    s1 = p1.predict_proba(te)[:, 1]
    p1x = M.pipeline(xgb(), False).fit(tr, tr.alvo, mod__sample_weight=reponderar(tr, "cruz"))
    s1x = p1x.predict_proba(te)[:, 1]
    th = limiares_orcamento(sv, va.alvo.values, va.localizacao.values)
    fr_loc = fracoes(sv, va.alvo.values, va.localizacao.values)
    fr_cruz = fracoes(sv, va.alvo.values, va.cruz.values)

    dec = {"E0 Base": M.decidir(s0, anos),
           "E1 Reponderação (localização)": M.decidir(s1, anos),
           "E5 Limiares fixos de 2018": np.array([int(s >= th[g]) for s, g in zip(s0, te.localizacao)]),
           "E5q Frações por grupo, recalculadas no ano": por_fracao(s0, anos, te.localizacao, fr_loc),
           "E1x Reponderação (cruzado)": M.decidir(s1x, anos),
           "E5qx Frações por grupo cruzado": por_fracao(s0, anos, te.cruz, fr_cruz)}
    score = {"E1 Reponderação (localização)": s1, "E1x Reponderação (cruzado)": s1x}

    linhas, grupos = [], []
    for k, p in dec.items():
        for ano in ANOS:
            m = (anos == ano).values
            gl, eod_l = medir(y[m], p[m], te.localizacao.values[m])
            gx, eod_x = medir(y[m], p[m], te.cruz.values[m])
            linhas.append({"estratégia": k, "ano": ano, "AUC": roc_auc_score(y[m], score.get(k, s0)[m]),
                           "sinalizadas": p[m].mean(), "recall": p[m][y[m] == 1].mean(),
                           "precisão": y[m][p[m] == 1].mean(), "EOD localização": eod_l, "EOD cruzado": eod_x,
                           "TPR rural": gl.loc["Rural", "TPR"], "TPR urbana": gl.loc["Urbana", "TPR"]})
            grupos.append(gx.reset_index().assign(estrategia=k, ano=ano))
    t, g = pd.DataFrame(linhas), pd.concat(grupos)
    t.to_csv(TABLES / "07b_testes.csv", index=False)
    g.to_csv(TABLES / "07b_grupos_cruzados.csv", index=False)
    pd.DataFrame({"grupo": list(fr_cruz), "fração cruzado": list(fr_cruz.values())}).to_csv(
        TABLES / "07b_fracoes.csv", index=False)

    T = t.set_index(["estratégia", "ano"])
    n_urb = int(va[va.localizacao == "Urbana"].alvo.sum())
    n_quil = int(g[(g.ano == 2019) & (g.estrategia == "E0 Base") & (g.g == "Rural · quilombola")].positivos.sum())
    v = lambda k, a, c: T.loc[(k, a), c]
    E0, E1, E5, E5q = "E0 Base", "E1 Reponderação (localização)", "E5 Limiares fixos de 2018", \
        "E5q Frações por grupo, recalculadas no ano"
    E1x, E5qx = "E1x Reponderação (cruzado)", "E5qx Frações por grupo cruzado"

    # ------------------------------------------------ figuras
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.4))
    cores = {E0: "#252525", E1: "#6baed6", E5: "#a1d99b", E5q: "#31a354"}
    for k, c in cores.items():
        s = t[t["estratégia"] == k]
        for ax, col in zip(axs, ["sinalizadas", "recall", "EOD localização"]):
            ax.plot(s.ano, s[col], marker="o", color=c, label=k.split(" ")[0])
    for ax, tit in zip(axs, ["% sinalizadas", "recall", "EOD rural × urbana"]):
        ax.set_title(tit, fontsize=10)
        ax.set_xticks(ANOS)
        ax.axvspan(2022.5, 2024.5, color="red", alpha=.06)
    axs[0].axhline(.25, color="grey", ls=":", lw=.7)
    axs[2].axhline(.1, color="grey", ls=":", lw=.7)
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "07b_recalculo.png", dpi=150)
    fig_a = fig

    gx = g[g.ano == 2019].pivot(index="g", columns="estrategia", values="TPR")[[E0, E1, E1x, E5q, E5qx]]
    nn = g[(g.ano == 2019) & (g.estrategia == E0)].set_index("g")
    fig, ax = plt.subplots(figsize=(11, 3.6))
    x = np.arange(len(gx))
    for i, (k, c) in enumerate(zip(gx.columns, ["#252525", "#6baed6", "#08519c", "#31a354", "#006d2c"])):
        ax.bar(x + (i - 2) * .16, gx[k], .16, color=c, label=k)
    ax.set_xticks(x, [f"{i}\nn={int(nn.loc[i, 'n'])}, alto risco={int(nn.loc[i, 'positivos'])}" for i in gx.index], fontsize=7)
    ax.set_ylabel("TPR (detecção)")
    ax.set_title("EF-AF 2019: detecção por grupo cruzado", fontsize=10)
    ax.legend(fontsize=6.5, ncol=3)
    fig.tight_layout()
    fig.savefig(FIGURES / "07b_cruzado.png", dpi=150)
    fig_b = fig

    # ------------------------------------------------ relatório
    def tabela(ks):
        s = t[t["estratégia"].isin(ks)]
        return pd.DataFrame({"estratégia": s["estratégia"].str.split(" ").str[0], "ano": s.ano.astype(str),
                             "sinaliz.": s.sinalizadas.map(lambda x: f"{x:.0%}"), "recall": s.recall.map(f2),
                             "precisão": s["precisão"].map(f2),
                             "TPR rur/urb": [f"{f2(a)} / {f2(b)}" for a, b in zip(s["TPR rural"], s["TPR urbana"])],
                             "EOD local.": s["EOD localização"].map(f2), "EOD cruzado": s["EOD cruzado"].map(f2)})

    r = Relatorio(SAIDA, "Fase 2 (testes complementares): limiares recalculados e mitigação interseccional")
    r.secao("O que foi testado")
    r.itens(["A. Recalcular a decisão a cada ano. No relatório 07, os limiares por grupo fixados em 2018 (E5) "
             "perderam o orçamento. E5q guarda da validação só a FRAÇÃO de cada grupo a sinalizar e a aplica "
             "dentro de cada grupo no ano corrente. Avaliado em 2019, 2022, 2023 e 2024.",
             "B. Proteger o cruzamento localização × localização diferenciada, em vez de só rural × urbana: "
             "reponderação cruzada (E1x) e frações cruzadas (E5qx).",
             "Mesmo modelo e protocolo do relatório 07 (XGBoost, treino 2016–17, validação 2018). Só EF-AF. "
             f"EOD calculado apenas entre grupos com ≥ {MIN_POS} escolas de alto risco."])
    r.tabela(pd.DataFrame({"grupo cruzado": list(fr_cruz), "fração a sinalizar (E5qx)":
                           [f"{x:.0%}" for x in fr_cruz.values()]}),
             "Tabela 1. Frações por grupo aprendidas na validação (2018)", fonte=7)

    r.secao("Principais resultados")
    r.itens([
        f"Recalcular por fração mantém o orçamento em todos os anos (E5q: {v(E5q, 2019, 'sinalizadas'):.0%} a "
        f"{v(E5q, 2024, 'sinalizadas'):.0%}), enquanto os limiares fixos (E5) caem para {v(E5, 2022, 'sinalizadas'):.0%} "
        f"em 2022 e {v(E5, 2024, 'sinalizadas'):.0%} em 2024.",
        f"E5q é a estratégia mais estável no tempo: EOD rural × urbana {f2(v(E5q, 2022, 'EOD localização'))} (2022), "
        f"{f2(v(E5q, 2023, 'EOD localização'))} (2023) e {f2(v(E5q, 2024, 'EOD localização'))} (2024), contra "
        f"{f2(v(E0, 2022, 'EOD localização'))}, {f2(v(E0, 2023, 'EOD localização'))} e "
        f"{f2(v(E0, 2024, 'EOD localização'))} da base. A reponderação (E1) perde efeito com o tempo "
        f"({f2(v(E1, 2019, 'EOD localização'))} → {f2(v(E1, 2024, 'EOD localização'))}).",
        f"Em 2019, porém, E5q passa do ponto: detecta {f2(v(E5q, 2019, 'TPR urbana'))} das urbanas e "
        f"{f2(v(E5q, 2019, 'TPR rural'))} das rurais (EOD {f2(v(E5q, 2019, 'EOD localização'))}). Com só {n_urb} escolas "
        "urbanas de alto risco na validação (2018), a fração urbana é estimada com pouca precisão.",
        "Atenção: o EF-AF é quase todo municipal, e o regime novo atinge a rede estadual. A estabilidade em 2023–24 "
        "não vale para o EM, onde o modelo inteiro quebra (relatório 05).",
        f"Interseccional (2019): EOD cruzado da base {f2(v(E0, 2019, 'EOD cruzado'))}. Proteger só a localização (E1) "
        f"leva a {f2(v(E1, 2019, 'EOD cruzado'))}; reponderação cruzada (E1x) a {f2(v(E1x, 2019, 'EOD cruzado'))}; "
        f"frações cruzadas (E5qx) a {f2(v(E5qx, 2019, 'EOD cruzado'))} (2022: {f2(v(E5qx, 2022, 'EOD cruzado'))}). "
        f"Mas E5qx sobre-detecta o grupo quilombola ({n_quil} escolas de alto risco em 2019): resultado instável.",
        "Proteger só rural × urbana deixa disparidade dentro do rural (terra indígena e quilombola abaixo de "
        "assentamento e 'sem diferenciação' na base e em E1, Figura 2)."])

    r.secao("A. Limiares recalculados a cada ano")
    r.figura(fig_a, "Figura 1. % sinalizadas, recall e EOD por ano. Faixa vermelha: regime novo da rede estadual.")
    r.tabela(tabela([E0, E1, E5, E5q]), "Tabela 2. Estratégias por ano (EF-AF)", fonte=6.5)

    r.secao("B. Mitigação interseccional")
    r.figura(fig_b, "Figura 2. Detecção (TPR) por grupo cruzado, 2019. Sem barra: grupo com menos de 5 escolas de alto risco.")
    r.tabela(tabela([E0, E1, E1x, E5q, E5qx])[lambda x: x.ano == "2019"],
             "Tabela 3. Proteger localização × proteger o cruzamento (2019)", fonte=6.5)
    nx = g[(g.ano == 2019) & (g.estrategia == E0)]
    r.tabela(pd.DataFrame({"grupo": nx.g, "escolas": nx.n.astype(int).map(milhar),
                           "alto risco": [n_pct(a, b) for a, b in zip(nx.positivos.astype(int), nx.n.astype(int))]}),
             "Tabela 4. Tamanho dos grupos cruzados, 2019 (alto risco: % do grupo)", fonte=7)

    r.secao("Conclusões para a Fase 3 (governança)")
    r.itens(["Se uma regra por grupo for usada, ela deve ser definida como FRAÇÃO a sinalizar em cada grupo e "
             "recalculada a cada ciclo. Limiares de escore fixos perdem o orçamento quando a distribuição muda.",
             "Frações para grupos pequenos (urbanas de alto risco, quilombola, terra indígena) precisam de mais de "
             "um ano de dados ou de intervalo de confiança; senão, sobre ou sub-corrigem.",
             "A auditoria deve incluir o cruzamento com localização diferenciada, com tamanho mínimo explícito; "
             "abaixo dele, avaliação qualitativa e participação das comunidades.",
             "Mudanças normativas continuam exigindo suspensão por rede/etapa (EM estadual), independentemente da mitigação.",
             "Esses requisitos entram como critérios do protocolo de governança (relatório 08)."])
    r.salvar()
    print(f"PDF: {SAIDA}")


if __name__ == "__main__":
    main()
