# Animações para os slides

Mídias de 1664×736 para a área do gráfico (barra e título ficam no PowerPoint).

```bash
cd slides
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python scripts/render.py            # todas as cenas
.venv/Scripts/python scripts/render.py KO3        # uma cena (ou um bloco: KO)
.venv/Scripts/python scripts/verificar_java.py    # confere os rótulos com o Java
```

Saída em `saida/<bloco>/`: `NN_nome.mp4` e o quadro final em `NN_nome.png`.

O dataset (`dados/`) é fictício e foi escolhido para ser didático, inclusive a seed do
k-means; `scripts/dataset.py --gerar` o recria. As threads são simuladas: as animações
mostram a divisão do trabalho, não tempos reais.
