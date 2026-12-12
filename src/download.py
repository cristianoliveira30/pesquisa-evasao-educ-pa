"""Download dos arquivos públicos do INEP para data/raw/.

Uso:  python -m src.download            (todos os anos de ANOS)
      python -m src.download 2023 2022  (anos específicos)

O servidor download.inep.gov.br envia a cadeia SSL incompleta. Em vez de
desligar a verificação, usamos certs/ca_bundle_inep.pem (CAs do sistema +
intermediária RNP ICPEdu, obtida do campo AIA do certificado do INEP).
"""
import sys
import time
from datetime import date
from pathlib import Path

import requests

from src.config import DATA_RAW, ROOT, ANOS

BASE = "https://download.inep.gov.br"
CA_BUNDLE = ROOT / "certs" / "ca_bundle_inep.pem"
CATALOGO = ROOT / "docs" / "catalogo_dados.md"

# Cada base: lista de padrões de URL tentados em ordem (o INEP muda nomes entre anos).
FONTES = {
    "censo_escolar": ["dados_abertos/microdados_censo_escolar_{a}.zip"],
    "rendimento": [
        "informacoes_estatisticas/indicadores_educacionais/{a}/tx_rend_escolas_{a}.zip",
        "informacoes_estatisticas/indicadores_educacionais/{a}/TX_REND_ESCOLAS_{a}.zip",
        "informacoes_estatisticas/indicadores_educacionais/{a}/TAXA_REND_{a}_ESCOLAS.zip",
        "informacoes_estatisticas/indicadores_educacionais/{a}/taxa_rendimento/tx_rendimento_escolas_{a}.zip",
    ],
    "distorcao": [
        "informacoes_estatisticas/indicadores_educacionais/{a}/TDI_{a}_ESCOLAS.zip",
        "informacoes_estatisticas/indicadores_educacionais/{a}/distorcao_idade_serie/tdi_escolas_{a}.zip",
    ],
    # INSE por escola: só edições do SAEB (anos ímpares a partir de 2019)
    "inse": [
        "informacoes_estatisticas/indicadores_educacionais/{a}/nivel_socioeconomico/INSE_{a}_ESCOLAS.xlsx",
        "informacoes_estatisticas/indicadores_educacionais/{a}/nivel_socioeconomico/INSE_{a}_escolas.xlsx",
    ],
}
# IDEB por escola: o arquivo da edição mais recente traz a série histórica (2005–2025).
for _etapa in ("anos_iniciais", "anos_finais", "ensino_medio"):
    FONTES[f"ideb_{_etapa}"] = [f"ideb/resultados/divulgacao_{_etapa}_escolas_{{a}}.zip"]
ANOS_BASE = {"inse": [2019, 2021, 2023],
             **{f"ideb_{e}": [2025] for e in ("anos_iniciais", "anos_finais", "ensino_medio")}}


def baixar(base: str, ano: int) -> Path | None:
    destino_dir = DATA_RAW / base
    destino_dir.mkdir(parents=True, exist_ok=True)
    for padrao in FONTES[base]:
        url = f"{BASE}/{padrao.format(a=ano)}"
        destino = destino_dir / Path(url).name
        if destino.exists():
            print(f"[ok]   {destino.name} (já existe)")
            return destino
        r = _get(url)
        if r.status_code != 200:
            continue
        tmp = destino.with_suffix(".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        tmp.rename(destino)
        _registrar(base, ano, url, destino)
        print(f"[novo] {destino.name} ({destino.stat().st_size / 1e6:.1f} MB)")
        return destino
    print(f"[FALHA] {base} {ano}: nenhuma URL encontrada")
    return None


def _get(url, tentativas=4):
    """GET com novas tentativas: o servidor do INEP às vezes derruba a conexão."""
    for i in range(tentativas):
        try:
            return requests.get(url, stream=True, verify=CA_BUNDLE, timeout=60)
        except requests.ConnectionError:
            if i == tentativas - 1:
                raise
            time.sleep(10 * (i + 1))


def _registrar(base, ano, url, destino):
    if not CATALOGO.exists():
        CATALOGO.write_text(
            "# Catálogo de dados brutos\n\n| Base | Ano | Arquivo | MB | URL | Acesso |\n|---|---|---|---|---|---|\n"
        )
    with open(CATALOGO, "a") as f:
        f.write(f"| {base} | {ano} | {destino.name} | {destino.stat().st_size / 1e6:.1f} | {url} | {date.today()} |\n")


if __name__ == "__main__":
    anos = [int(a) for a in sys.argv[1:]] or ANOS + [2025]
    for ano in anos:
        for base in FONTES:
            if ano in ANOS_BASE.get(base, [ano]):
                baixar(base, ano)
