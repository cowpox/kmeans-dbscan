"""Renderiza as cenas em ``saida/<bloco>/NN_nome.mp4`` e o quadro final em ``.png``.

Uso (de dentro de slides/):
    .venv/Scripts/python scripts/render.py            # todas
    .venv/Scripts/python scripts/render.py KO         # um bloco
    .venv/Scripts/python scripts/render.py KO3 KO4    # cenas específicas
    ... --rapido                                      # metade da resolução, 15 fps
"""
import shutil
import subprocess
import sys

from manim import config, tempconfig
from PIL import Image

import tema
import cenas_kmeans

CENAS = cenas_kmeans.CENAS
SAIDA = tema.RAIZ / "saida"


def renderizar(bloco, numero, nome, classe, rapido):
    destino = SAIDA / bloco
    destino.mkdir(parents=True, exist_ok=True)
    base = f"{numero:02d}_{nome}"
    ajustes = {
        "media_dir": str(SAIDA / "_manim"),
        "output_file": f"{bloco}_{base}",
        "disable_caching": True,
        "verbosity": "WARNING",
        "progress_bar": "none",
    }
    if rapido:
        ajustes.update(pixel_width=tema.LARGURA // 2, pixel_height=tema.ALTURA // 2,
                       frame_rate=15)
    with tempconfig(ajustes):
        cena = classe()
        cena.render()
        shutil.copy(cena.renderer.file_writer.movie_file_path, destino / f"{base}.mp4")
        Image.fromarray(cena.renderer.get_frame()).convert("RGB").save(destino / f"{base}.png")
    print(f"{bloco}{numero}: {destino / base}.mp4", flush=True)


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
