"""Identidade visual e medidas das mídias.

Tudo é desenhado em pixels da mídia (origem no canto superior esquerdo);
``ponto(x, y)`` converte para as unidades do Manim.
"""
from pathlib import Path

import manimpango
import numpy as np
from manim import Text, config

RAIZ = Path(__file__).resolve().parent.parent  # pasta slides/
FONTES = RAIZ / "fontes"

# Área do gráfico no slide de 1920x1080 (barra e título ficam no PowerPoint).
LARGURA, ALTURA, FPS = 1664, 736, 30
PX_POR_UNIDADE = ALTURA / 8.0

config.pixel_width = LARGURA
config.pixel_height = ALTURA
config.frame_rate = FPS
config.frame_height = 8.0
config.frame_width = LARGURA / PX_POR_UNIDADE
config.background_color = "#ffffff"

# Cores do modelo de slides.
TINTA = "#0f2a1d"
TEXTO = "#2f3b35"
CINZA = "#4a5a52"
LINHA = "#dae6de"
VERDE = "#0a9150"
VERDE_TXT = "#0a7a3e"
VERDE_ESCURO = "#034a2a"
VERDE_BORDA = "#6bbf8e"
VERDE_CLARO = "#e3f5ea"
VERDE_FUNDO = "#f2f9f4"
AMBAR = "#e0a63c"
AMBAR_TXT = "#8a5a0b"
AMBAR_FUNDO = "#fdf4e3"
ROXO = "#9358c4"
BRANCO = "#ffffff"

# Cores dos clusters (as mesmas do artifact interativo).
CLUSTERS = ["#2f7fd0", "#d0542f", "#2a9a68", "#9358c4"]
SEM_ROTULO = "#b4bdb8"
# Faixas das threads: tons neutros, para não confundir com os clusters.
FAIXAS = ["#dfe8e2", "#c3d3c9", "#dfe8e2", "#c3d3c9"]

FONTE_TEXTO = "Open Sans"
FONTE_ROTULO = "Quicksand"


def px(valor):
    """Comprimento em pixels para unidades do Manim."""
    return valor / PX_POR_UNIDADE


def ponto(x, y):
    """Posição em pixels (origem no topo esquerdo) para coordenadas do Manim."""
    return np.array([px(x - LARGURA / 2), px(ALTURA / 2 - y), 0.0])


for arquivo in ("OpenSans.ttf", "Quicksand.ttf"):
    if not manimpango.register_font(str(FONTES / arquivo)):
        raise RuntimeError(f"Não foi possível registrar a fonte {arquivo}")

# Altura da maiúscula em relação ao corpo da fonte (Open Sans e Quicksand ~0,71).
_ALTURA_MAIUSCULA = 0.71
_CORPO_BASE = 96
_cache_altura = {}


def texto(conteudo, tamanho, cor=TINTA, peso="NORMAL", fonte=FONTE_TEXTO):
    """Texto com corpo ``tamanho`` em pixels.

    Renderiza grande e reduz, porque o Pango espaça mal letras pequenas.
    """
    chave = (fonte, peso)
    if chave not in _cache_altura:
        _cache_altura[chave] = Text("H", font=fonte, weight=peso, font_size=_CORPO_BASE).height
    escala = px(tamanho * _ALTURA_MAIUSCULA) / _cache_altura[chave]
    return Text(
        conteudo, font=fonte, weight=peso, color=cor, font_size=_CORPO_BASE
    ).scale(escala)
