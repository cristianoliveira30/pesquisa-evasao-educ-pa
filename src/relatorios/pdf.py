"""Utilitário mínimo para relatórios PDF de trabalho (matplotlib, sem dependências extras).

Os PDFs são rascunhos por análise; a formatação final será unificada depois.
"""
import textwrap
from datetime import date

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

A4 = (8.27, 11.69)


class Relatorio:
    def __init__(self, caminho, titulo):
        self.pdf = PdfPages(caminho)
        self.titulo = titulo
        self._nova_pagina()
        self._escrever(titulo, tam=15, negrito=True)
        self._escrever(f"Rascunho gerado em {date.today():%d/%m/%Y}", tam=8, cor="gray")
        self.y -= 0.01

    def _nova_pagina(self):
        if getattr(self, "fig", None) is not None:
            self.pdf.savefig(self.fig)
            plt.close(self.fig)
        self.fig = plt.figure(figsize=A4)
        self.y = 0.95

    def _escrever(self, texto, tam=9.5, negrito=False, cor="black", largura=None, recuo=0.0):
        largura = largura or int(100 * 9.5 / tam * (0.92 if negrito else 1))
        for linha in textwrap.wrap(texto, largura) or [""]:
            if self.y < 0.05:
                self._nova_pagina()
            self.fig.text(0.07 + recuo, self.y, linha, fontsize=tam, color=cor,
                          weight="bold" if negrito else "normal", family="DejaVu Sans")
            self.y -= tam / 600 + 0.006

    def secao(self, titulo):
        if self.y < 0.22:  # evita título órfão no pé da página
            self._nova_pagina()
        self.y -= 0.012
        self._escrever(titulo, tam=12, negrito=True)

    def paragrafo(self, texto):
        self._escrever(texto)
        self.y -= 0.006

    def itens(self, itens):
        for i in itens:
            self._escrever("• " + i, largura=96, recuo=0.01)
        self.y -= 0.006

    def tabela(self, df, titulo=None, fonte=7.5):
        altura = 0.022 * (len(df) + 1)
        if self.y - altura < 0.05:
            self._nova_pagina()
        if titulo:
            self._escrever(titulo, tam=9, negrito=True)
        ax = self.fig.add_axes([0.07, self.y - altura, 0.86, altura])
        ax.axis("off")
        t = ax.table(cellText=df.astype(str).values, colLabels=list(df.columns),
                     loc="upper left", cellLoc="center")
        t.auto_set_font_size(False)
        t.set_fontsize(fonte)
        t.scale(1, 1.15)
        self.y -= altura + 0.02

    def figura(self, fig, legenda=None):
        """Insere uma figura matplotlib, com altura proporcional ao seu formato."""
        w, h = fig.get_size_inches()
        altura = 0.86 * A4[0] / A4[1] * h / w
        if self.y - altura < 0.05:
            self._nova_pagina()
        fig.canvas.draw()
        img = fig.canvas.buffer_rgba()
        ax = self.fig.add_axes([0.07, self.y - altura, 0.86, altura])
        ax.imshow(img)
        ax.axis("off")
        plt.close(fig)
        self.y -= altura + 0.01
        if legenda:
            self._escrever(legenda, tam=8, cor="dimgray")
            self.y -= 0.008

    def salvar(self):
        self._nova_pagina()
        plt.close(self.fig)
        self.fig = None
        self.pdf.close()
