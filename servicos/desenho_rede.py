"""
Desenho da rede internacional como imagem PNG.

A figura é montada em memória com o Matplotlib (backend Agg, sem janelas e
sem gravar arquivos) a partir da lista de adjacência do Grafo, e devolvida
como data URI para ser usada direto em <img src="...">. A moldura da imagem
(legenda, texto alternativo e avisos) fica no template.
"""

import base64
import io
from decimal import Decimal

import matplotlib

matplotlib.use("Agg")

from matplotlib.figure import Figure  # noqa: E402

from dados_site.posicoes_rede import POSICOES  # noqa: E402

# Cores do desenho.
COR_ORIGEM = "#0b4cb5"
COR_DESTINO = "#1f9d55"
COR_DESTAQUE = "#0b4cb5"
COR_DESTAQUE_CLARA = "#cfe0fb"
COR_NEUTRA = "#eef1f5"
COR_BORDA_NEUTRA = "#8994a3"
COR_ARESTA_NEUTRA = "#9aa5b1"

# Posição de reserva para países cadastrados depois e sem posição fixa:
# colunas na margem direita, além de ID e JP, empilhando para baixo.
X_RESERVA = max(x for x, _ in POSICOES.values()) + 70
Y_RESERVA = max(y for _, y in POSICOES.values())
PASSO_Y_RESERVA = 30
LINHAS_POR_COLUNA = 9
PASSO_X_RESERVA = 45


def posicoes_para_desenho(codigos):
    """
    Devolve {codigo: (x, y)} para todos os códigos recebidos.

    Países com posição fixa usam POSICOES. Os demais, em ordem alfabética,
    ocupam as posições de reserva na margem direita, para que o desenho
    nunca quebre quando um país novo é cadastrado.
    """
    posicoes = {}
    sem_posicao = []

    for codigo in sorted(codigos):
        if codigo in POSICOES:
            posicoes[codigo] = POSICOES[codigo]
        else:
            sem_posicao.append(codigo)

    for indice, codigo in enumerate(sem_posicao):
        coluna, linha = divmod(indice, LINHAS_POR_COLUNA)
        posicoes[codigo] = (X_RESERVA + coluna * PASSO_X_RESERVA,
                            Y_RESERVA - linha * PASSO_Y_RESERVA)

    return posicoes


def _rotulo_peso(valor, peso):
    """Texto do rótulo de uma aresta: '42 ms' ou '9,29 UC' (vírgula decimal)."""
    if peso == "custo_uc":
        return f"{Decimal(str(valor)):.2f} UC".replace(".", ",")
    return f"{valor} ms"


def _arestas_do_grafo(adjacencia, peso):
    """
    Lista cada conexão uma única vez, já que o Grafo não é direcionado
    e a lista de adjacência traz as duas pontas.

    Devolve [(a, b, rotulo)] com a < b.
    """
    chave = "custo_uc" if peso == "custo_uc" else "latencia_ms"
    arestas = []
    for codigo, vizinhos in adjacencia.items():
        for item in vizinhos:
            if codigo < item["vizinho"]:
                arestas.append((codigo, item["vizinho"],
                                _rotulo_peso(item[chave], peso)))
    return arestas


def desenhar(grafo, destaque_vertices=(), destaque_arestas=(), origem=None,
             destino=None, peso="latencia_ms"):
    """
    Desenha a rede e devolve "data:image/png;base64,...".

    grafo: objeto Grafo (só usa lista_adjacencia()).
    destaque_vertices: códigos a destacar (percurso ou ordem de visita).
    destaque_arestas: pares (a, b) a destacar; a ordem do par não importa,
        porque as conexões não têm direção.
    origem, destino: códigos pintados de azul e de verde.
    peso: "latencia_ms" (rótulos em ms) ou "custo_uc" (rótulos em UC).
    """
    adjacencia = grafo.lista_adjacencia()
    posicoes = posicoes_para_desenho(adjacencia.keys())
    vertices_em_destaque = set(destaque_vertices)
    arestas_em_destaque = {frozenset(par) for par in destaque_arestas}

    xs = [x for x, _ in posicoes.values()] or [0]
    ys = [y for _, y in posicoes.values()] or [0]

    figura = Figure(figsize=(12, 5.6), dpi=110)
    eixo = figura.add_subplot(111)
    eixo.set_xlim(min(xs) - 40, max(xs) + 40)
    eixo.set_ylim(min(ys) - 35, max(ys) + 35)
    eixo.axis("off")

    arestas = _arestas_do_grafo(adjacencia, peso)

    # Arestas comuns primeiro (cinza tracejado); as destacadas vêm por cima.
    for destacadas in (False, True):
        for a, b, rotulo in arestas:
            if (frozenset((a, b)) in arestas_em_destaque) != destacadas:
                continue
            (xa, ya), (xb, yb) = posicoes[a], posicoes[b]
            if destacadas:
                eixo.plot([xa, xb], [ya, yb], color=COR_DESTAQUE, linewidth=3.4,
                          solid_capstyle="round", zorder=3)
            else:
                eixo.plot([xa, xb], [ya, yb], color=COR_ARESTA_NEUTRA, linewidth=1.1,
                          linestyle=(0, (5, 4)), zorder=1)
            eixo.text((xa + xb) / 2, (ya + yb) / 2, rotulo, ha="center",
                      va="center", fontsize=7.5,
                      fontweight="bold" if destacadas else "normal",
                      color=COR_DESTAQUE if destacadas else "#52606d",
                      bbox={"boxstyle": "round,pad=0.15", "facecolor": "white",
                            "edgecolor": "none", "alpha": 0.9},
                      zorder=4 if destacadas else 2)

    # Vértices: origem azul, destino verde, destacados em azul claro, demais neutros.
    for codigo, (x, y) in posicoes.items():
        cor_texto = "#243b53"
        if codigo == origem:
            preenchimento, borda, largura, cor_texto = COR_ORIGEM, COR_ORIGEM, 2, "white"
        elif codigo == destino:
            preenchimento, borda, largura, cor_texto = COR_DESTINO, COR_DESTINO, 2, "white"
        elif codigo in vertices_em_destaque:
            preenchimento, borda, largura = COR_DESTAQUE_CLARA, COR_DESTAQUE, 2.6
        else:
            preenchimento, borda, largura = COR_NEUTRA, COR_BORDA_NEUTRA, 1.4

        eixo.scatter([x], [y], s=620, facecolor=preenchimento, edgecolor=borda,
                     linewidth=largura, zorder=5)
        eixo.text(x, y, codigo, ha="center", va="center", fontsize=9.5,
                  fontweight="bold", color=cor_texto, zorder=6)

    figura.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)

    memoria = io.BytesIO()
    figura.savefig(memoria, format="png", facecolor="white")
    conteudo = base64.b64encode(memoria.getvalue()).decode("ascii")
    return f"data:image/png;base64,{conteudo}"
