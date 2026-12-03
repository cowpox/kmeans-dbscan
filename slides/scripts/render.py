"""Renderiza as cenas em ``saida/<bloco>/NN_nome.mp4`` e o quadro final em ``.png``.

Cenas com mais de um trecho (um por balão) saem como ``NN_nome_1``, ``NN_nome_2``, ...

Uso (de dentro de slides/):
    .venv/Scripts/python scripts/render.py            # todas
    .venv/Scripts/python scripts/render.py KO         # um bloco
    .venv/Scripts/python scripts/render.py KO3 KO4    # cenas específicas
    ... --rapido                                      # metade da resolução, 15 fps
"""
import re
import shutil
import subprocess
import sys

import av
from manim import config, tempconfig

import tema
import cenas_kmeans
import cenas_kmeans_par
import cenas_dbscan
import cenas_dbscan_par
import cenas_comparacao

CENAS = cenas_kmeans.CENAS + cenas_kmeans_par.CENAS + cenas_dbscan.CENAS + cenas_dbscan_par.CENAS + cenas_comparacao.CENAS
SAIDA = tema.RAIZ / "saida"


def ultimo_quadro(video):
    with av.open(str(video)) as arquivo:
        for quadro in arquivo.decode(video=0):
            pass
    return quadro.to_image()


def renderizar(bloco, numero, nome, classe, rapido):
    destino = SAIDA / bloco
    destino.mkdir(parents=True, exist_ok=True)
    base = f"{numero:02d}_{nome}"
    ajustes = {
        "media_dir": str(SAIDA / "_manim"),
        "output_file": f"{bloco}_{base}",
        "disable_caching": True,
        "save_sections": True,
        "verbosity": "WARNING",
        "progress_bar": "none",
    }
    if rapido:
        ajustes.update(pixel_width=tema.LARGURA // 2, pixel_height=tema.ALTURA // 2,
                       frame_rate=15)
    with tempconfig(ajustes):
        cena = classe()
        cena.render()
        escritor = cena.renderer.file_writer
        trechos = [escritor.sections_output_dir / s.video for s in escritor.sections if s.video]
        # Apaga o que sobrou de uma renderização anterior desta cena.
        for antigo in destino.iterdir():
            if re.fullmatch(rf"{base}(_\d+)?\.(mp4|png)", antigo.name):
                antigo.unlink()
        for i, trecho in enumerate(trechos, 1):
            nome_trecho = base if len(trechos) == 1 else f"{base}_{i}"
            shutil.copy(trecho, destino / f"{nome_trecho}.mp4")
            ultimo_quadro(trecho).save(destino / f"{nome_trecho}.png")
    print(f"{bloco}{numero}: {destino / base} ({len(trechos)} trechos)", flush=True)


def main():
    pedidos = [a for a in sys.argv[1:] if not a.startswith("--")]
    rapido = "--rapido" in sys.argv
    escolhidas = [
        c for c in CENAS
        if not pedidos or c[0] in pedidos or f"{c[0]}{c[1]}" in pedidos
    ]
    if not escolhidas:
        raise SystemExit(f"Nenhuma cena corresponde a {pedidos}")
    if len(escolhidas) == 1:
        renderizar(*escolhidas[0], rapido)
        return
    # Uma cena por processo: o Manim acumula memória entre cenas no mesmo processo.
    for bloco, numero, _, _ in escolhidas:
        extra = ["--rapido"] if rapido else []
        subprocess.run([sys.executable, __file__, f"{bloco}{numero}", *extra], check=True)


if __name__ == "__main__":
    main()
