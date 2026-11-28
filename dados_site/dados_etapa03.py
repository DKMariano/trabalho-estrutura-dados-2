"""
DGB SIM — Etapa 03 — SUBSTITUTO TEMPORÁRIO DA ESTRUTURA (Integrante 1).

ATENÇÃO: este arquivo inteiro será APAGADO antes da entrega (D-05, D-07).
Os dados demonstrativos antigos (cenários BR -> IT, instrumentação fictícia
etc.) já foram removidos. Sobrou só o substituto abaixo, com a mesma
interface das seções 4.4, 4.5 e 4.6 do Planejamento.
"""


# =============================================================================
# ATENÇÃO!!!!!
# =============================================================================
#
# Guilherme e Bruno Bruno, tudo abaixo imita, com OS MESMOS NOMES E RETORNOS, 
# o que o Planejamento da Etapa 3 define:
#   - carregar_rede()      -> arquivos/persistencia_rede.py   (seção 4.4)
#   - GrafoDemonstrativo   -> estruturas/grafo.py, classe Grafo (seção 4.5)
#   - desenhar()           -> servicos/desenho_rede.py        (seção 4.6)
#
# Serve para o serviço (servicos/rede.py), as rotas e as telas funcionarem
# antes da entrega da estrutura real. Diferenças em relação à versão real:
#   - BFS, DFS e Dijkstra são feitos aqui em Python puro; na versão real
#     quem executa é o igraph (PD-03). A ordem de visita do BFS e do DFS
#     pode ser diferente da do igraph;
#   - desenhar() devolve um quadro provisório (SVG), não o PNG do igraph.
#
# Esta seção será APAGADA junto com o arquivo (D-05, D-07).
# A troca acontece nas linhas marcadas "ATENÇÃO" em app.py, servicos/rede.py e rotas/admin.py.

import heapq
import json
import time
from base64 import b64encode
from datetime import datetime
from decimal import Decimal
from html import escape


# Mesmo conteúdo do Anexo A do Planejamento (futuro arquivos/rede.json).
REDE_JSON_DEMONSTRACAO = """
{
  "descricao": "Rede internacional simulada do DGB SIM (valores simulados)",
  "simulado": true,
  "unidades": {"latencia": "ms", "custo": "UC", "distancia": "km"},
  "conexoes": [
    {"origem": "BR", "destino": "UY", "distancia_km": 2280, "latencia_ms": 42, "custo_uc": 9.29},
    {"origem": "UY", "destino": "CL", "distancia_km": 1343, "latencia_ms": 30, "custo_uc": 7.86},
    {"origem": "BR", "destino": "CL", "distancia_km": 3014, "latencia_ms": 47, "custo_uc": 10.79},
    {"origem": "BR", "destino": "PT", "distancia_km": 7278, "latencia_ms": 104, "custo_uc": 20.33},
    {"origem": "CL", "destino": "PA", "distancia_km": 4810, "latencia_ms": 73, "custo_uc": 13.10},
    {"origem": "PA", "destino": "CR", "distancia_km": 511, "latencia_ms": 23, "custo_uc": 6.19},
    {"origem": "CR", "destino": "MX", "distancia_km": 1931, "latencia_ms": 37, "custo_uc": 8.74},
    {"origem": "PA", "destino": "MX", "distancia_km": 2409, "latencia_ms": 43, "custo_uc": 9.47},
    {"origem": "MX", "destino": "CA", "distancia_km": 3603, "latencia_ms": 54, "custo_uc": 11.67},
    {"origem": "CA", "destino": "GB", "distancia_km": 5361, "latencia_ms": 80, "custo_uc": 17.43},
    {"origem": "PT", "destino": "ES", "distancia_km": 503, "latencia_ms": 15, "custo_uc": 6.98},
    {"origem": "PT", "destino": "GB", "distancia_km": 1585, "latencia_ms": 29, "custo_uc": 8.63},
    {"origem": "ES", "destino": "IT", "distancia_km": 1364, "latencia_ms": 26, "custo_uc": 8.29},
    {"origem": "IT", "destino": "GB", "distancia_km": 1435, "latencia_ms": 27, "custo_uc": 8.40},
    {"origem": "GB", "destino": "NO", "distancia_km": 1153, "latencia_ms": 23, "custo_uc": 7.96},
    {"origem": "NO", "destino": "SE", "distancia_km": 416, "latencia_ms": 14, "custo_uc": 6.85},
    {"origem": "SE", "destino": "FI", "distancia_km": 396, "latencia_ms": 18, "custo_uc": 6.43},
    {"origem": "FI", "destino": "RU", "distancia_km": 892, "latencia_ms": 28, "custo_uc": 6.77},
    {"origem": "RU", "destino": "CN", "distancia_km": 5794, "latencia_ms": 89, "custo_uc": 17.68},
    {"origem": "CN", "destino": "JP", "distancia_km": 2098, "latencia_ms": 35, "custo_uc": 9.39},
    {"origem": "CN", "destino": "IN", "distancia_km": 3780, "latencia_ms": 60, "custo_uc": 11.54},
    {"origem": "IN", "destino": "TH", "distancia_km": 2915, "latencia_ms": 53, "custo_uc": 9.82},
    {"origem": "TH", "destino": "MY", "distancia_km": 1188, "latencia_ms": 32, "custo_uc": 7.23},
    {"origem": "MY", "destino": "ID", "distancia_km": 1187, "latencia_ms": 32, "custo_uc": 7.22},
    {"origem": "ID", "destino": "JP", "distancia_km": 5789, "latencia_ms": 85, "custo_uc": 14.57},
    {"origem": "IT", "destino": "IN", "distancia_km": 5916, "latencia_ms": 91, "custo_uc": 17.87}
  ]
}
"""


def carregar_rede(caminho=None):
    """
    Imita persistencia_rede.carregar_rede (4.4): devolve o dicionário do
    rede.json com o custo lido como Decimal. Aqui o texto vem da constante.
    """
    return json.loads(REDE_JSON_DEMONSTRACAO, parse_float=Decimal)


class GrafoDemonstrativo:
    """Mesma interface da classe Grafo do Planejamento (seção 4.5)."""

    CRITERIOS = {"menor_latencia": "latencia_ms", "menor_custo": "custo_uc"}
    MAX_EVENTOS = 8
    CAMPOS = ("origem", "destino", "distancia_km", "latencia_ms", "custo_uc")
    ALGORITMOS = ("bfs", "dfs", "dijkstra")

    def __init__(self):
        self.erro = None
        self.conexoes = []              # conexões válidas lidas do rede.json
        self.conexoes_ignoradas = []    # textos como "BR–PT"
        self.vertices = []              # códigos em ordem alfabética
        self.adjacencia = {}            # {codigo: {vizinho: conexao}}
        self._carregado = False
        self._contadores = {
            nome: {"execucoes": 0, "sucessos": 0, "falhas": 0,
                   "tempo_total_ns": 0, "tempo_max_ns": 0}
            for nome in self.ALGORITMOS
        }
        self._eventos = []

    @property
    def disponivel(self):
        return self._carregado and self.erro is None

    # ----------------------------------------------------------------- carga

    def carregar(self, conexoes, codigos_paises):
        """Valida as conexões (4.3); se alguma for inválida, lança ValueError."""
        problemas = []
        pares = set()

        for numero, conexao in enumerate(conexoes, start=1):
            faltando = [campo for campo in self.CAMPOS if conexao.get(campo) is None]
            if faltando:
                problemas.append(f"conexão {numero}: falta {', '.join(faltando)}")
                continue

            rotulo = f"{conexao['origem']}–{conexao['destino']}"
            for campo in ("distancia_km", "latencia_ms", "custo_uc"):
                if conexao[campo] <= 0:
                    problemas.append(f"{rotulo}: {campo} deve ser maior que zero")

            if conexao["origem"] == conexao["destino"]:
                problemas.append(f"{rotulo}: origem igual ao destino")

            par = frozenset((conexao["origem"], conexao["destino"]))
            if par in pares:
                problemas.append(f"{rotulo}: conexão repetida")
            pares.add(par)

        if problemas:
            raise ValueError("; ".join(problemas))

        self.conexoes = [dict(conexao) for conexao in conexoes]
        self._carregado = True
        self.sincronizar(codigos_paises)

    def sincronizar(self, codigos_paises):
        """Remonta os vértices pela Tabela Hash (D-03). Não zera as métricas."""
        self.vertices = sorted(codigos_paises)
        self.adjacencia = {codigo: {} for codigo in self.vertices}
        self.conexoes_ignoradas = []

        for conexao in self.conexoes:
            a, b = conexao["origem"], conexao["destino"]
            if a in self.adjacencia and b in self.adjacencia:
                self.adjacencia[a][b] = conexao
                self.adjacencia[b][a] = conexao
            else:
                self.conexoes_ignoradas.append(f"{a}–{b}")

    def contem(self, codigo):
        return codigo in self.adjacencia

    def _exigir(self, codigo):
        if not self.contem(codigo):
            raise ValueError(f"País “{codigo}” não está no Grafo.")

    def _vizinhos(self, codigo):
        return sorted(self.adjacencia[codigo])

    # ------------------------------------------------------------ algoritmos

    def bfs(self, origem):
        inicio = time.perf_counter_ns()
        try:
            self._exigir(origem)
        except ValueError:
            self._registrar("bfs", origem, None, False, "Origem fora do Grafo", None, inicio)
            raise

        nivel = {origem: 0}
        ordem, predecessores, arestas = [origem], {}, []
        fila = [origem]

        while fila:
            atual = fila.pop(0)
            for vizinho in self._vizinhos(atual):
                if vizinho not in nivel:
                    nivel[vizinho] = nivel[atual] + 1
                    predecessores[vizinho] = atual
                    arestas.append([atual, vizinho])
                    ordem.append(vizinho)
                    fila.append(vizinho)

        niveis = []
        for codigo in ordem:
            if not niveis or niveis[-1][0] != nivel[codigo]:
                niveis.append([nivel[codigo], []])
            niveis[-1][1].append(codigo)

        self._registrar("bfs", origem, None, True,
                        f"{len(ordem)} países visitados", len(ordem), inicio)
        return {"algoritmo": "bfs", "origem": origem, "ordem": ordem,
                "niveis": niveis, "predecessores": predecessores,
                "arestas_percorridas": arestas, "visitados": len(ordem)}

    def dfs(self, origem):
        inicio = time.perf_counter_ns()
        try:
            self._exigir(origem)
        except ValueError:
            self._registrar("dfs", origem, None, False, "Origem fora do Grafo", None, inicio)
            raise

        ordem, predecessores, arestas = [], {}, []

        def visitar(codigo):
            ordem.append(codigo)
            for vizinho in self._vizinhos(codigo):
                if vizinho not in ordem:
                    predecessores[vizinho] = codigo
                    arestas.append([codigo, vizinho])
                    visitar(vizinho)

        visitar(origem)

        self._registrar("dfs", origem, None, True,
                        f"{len(ordem)} países visitados", len(ordem), inicio)
        return {"algoritmo": "dfs", "origem": origem, "ordem": ordem,
                "predecessores": predecessores,
                "arestas_percorridas": arestas, "visitados": len(ordem)}

    def menor_caminho(self, origem, destino, criterio="menor_latencia"):
        inicio = time.perf_counter_ns()
        try:
            if criterio not in self.CRITERIOS:
                raise ValueError(f"Critério inválido: {criterio!r}.")
            self._exigir(origem)
            self._exigir(destino)
        except ValueError as erro:
            self._registrar("dijkstra", origem, destino, False, str(erro), None, inicio)
            raise

        peso = self.CRITERIOS[criterio]
        caminho = self._dijkstra(origem, destino, peso)

        if caminho is None:
            self._registrar("dijkstra", origem, destino, True, "Sem caminho", None, inicio)
            return None

        rota = self._montar_rota(caminho, criterio, peso)
        total = (f"{rota['latencia_total_ms']} ms" if peso == "latencia_ms"
                 else f"{rota['custo_total_uc']} UC")
        self._registrar("dijkstra", origem, destino, True,
                        f"{' → '.join(caminho)} ({total})", None, inicio)
        return rota

    def _dijkstra(self, origem, destino, peso):
        distancia = {origem: 0.0}
        anterior = {}
        fechados = set()
        fila = [(0.0, origem)]

        while fila:
            atual_dist, atual = heapq.heappop(fila)
            if atual in fechados:
                continue
            fechados.add(atual)
            if atual == destino:
                break
            for vizinho in self._vizinhos(atual):
                nova = atual_dist + float(self.adjacencia[atual][vizinho][peso])
                if vizinho not in distancia or nova < distancia[vizinho]:
                    distancia[vizinho] = nova
                    anterior[vizinho] = atual
                    heapq.heappush(fila, (nova, vizinho))

        if destino not in fechados:
            return None

        caminho = [destino]
        while caminho[-1] != origem:
            caminho.append(anterior[caminho[-1]])
        caminho.reverse()
        return caminho

    def _montar_rota(self, caminho, criterio, peso):
        """Totais somados em Decimal a partir das conexões originais (4.5.2)."""
        trechos = []
        latencia, custo, distancia = 0, Decimal("0.00"), 0

        for a, b in zip(caminho, caminho[1:]):
            conexao = self.adjacencia[a][b]
            latencia += conexao["latencia_ms"]
            custo += conexao["custo_uc"]
            distancia += conexao["distancia_km"]
            trechos.append({
                "origem": a, "destino": b,
                "distancia_km": conexao["distancia_km"],
                "latencia_ms": conexao["latencia_ms"],
                "custo_uc": conexao["custo_uc"],
                "latencia_acumulada_ms": latencia,
                "custo_acumulado_uc": custo,
            })

        return {
            "origem": caminho[0], "destino": caminho[-1],
            "criterio": criterio, "peso": peso,
            "caminho": caminho, "saltos": len(caminho) - 1,
            "trechos": trechos,
            "distancia_total_km": distancia,
            "latencia_total_ms": latencia,
            "custo_total_uc": custo,
        }

    # ------------------------------------------------- representação e métricas

    def lista_adjacencia(self):
        return {
            codigo: [
                {"vizinho": vizinho,
                 "latencia_ms": self.adjacencia[codigo][vizinho]["latencia_ms"],
                 "custo_uc": self.adjacencia[codigo][vizinho]["custo_uc"]}
                for vizinho in self._vizinhos(codigo)
            ]
            for codigo in self.vertices
        }

    def estatisticas(self):
        graus = {codigo: len(self.adjacencia[codigo]) for codigo in self.vertices}
        maior = max(graus.values(), default=0)
        isolados = [codigo for codigo, grau in graus.items() if grau == 0]
        return {
            "paises": len(self.vertices),
            "conexoes": sum(graus.values()) // 2,
            "isolados": len(isolados),
            "paises_isolados": isolados,
            "maior_grau": maior,
            "paises_maior_grau": [c for c, g in graus.items() if g == maior] if maior else [],
            "graus": graus,
            "conexoes_ignoradas": list(self.conexoes_ignoradas),
        }

    def metricas(self):
        algoritmos = []
        for nome in self.ALGORITMOS:
            c = self._contadores[nome]
            medio = c["tempo_total_ns"] / c["execucoes"] / 1000 if c["execucoes"] else 0.0
            algoritmos.append({
                "algoritmo": nome,
                "execucoes": c["execucoes"],
                "sucessos": c["sucessos"],
                "falhas": c["falhas"],
                "tempo_medio_us": round(medio, 1),
                "tempo_max_us": round(c["tempo_max_ns"] / 1000, 1),
            })
        return {"algoritmos": algoritmos, "eventos": list(self._eventos)}

    def _registrar(self, algoritmo, origem, destino, sucesso, resultado, visitados, inicio_ns):
        tempo_ns = time.perf_counter_ns() - inicio_ns
        c = self._contadores[algoritmo]
        c["execucoes"] += 1
        c["sucessos" if sucesso else "falhas"] += 1
        c["tempo_total_ns"] += tempo_ns
        c["tempo_max_ns"] = max(c["tempo_max_ns"], tempo_ns)

        # Mais recente primeiro; guarda só as últimas MAX_EVENTOS.
        self._eventos.insert(0, {
            "hora": datetime.now().strftime("%H:%M:%S"),
            "algoritmo": algoritmo, "origem": origem, "destino": destino,
            "resultado": resultado, "sucesso": sucesso,
            "visitados": visitados, "tempo_us": round(tempo_ns / 1000, 1),
        })
        del self._eventos[self.MAX_EVENTOS:]


def desenhar(grafo, destaque_vertices=(), destaque_arestas=(), origem=None,
             destino=None, peso="latencia_ms"):
    """
    Imita desenho_rede.desenhar (4.6): devolve uma data URI pronta para <img>.
    Aqui é só um quadro provisório (SVG) descrevendo o que seria destacado.
    """
    unidade = "UC" if peso == "custo_uc" else "ms"
    destaque = list(destaque_vertices)

    if destino and destaque:
        detalhe = " → ".join(destaque)
    elif origem:
        detalhe = f"Percurso a partir de {origem} · {len(destaque)} países"
    else:
        estat = grafo.estatisticas()
        detalhe = f"Rede completa · {estat['paises']} países · {estat['conexoes']} conexões"

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="420">'
        '<rect x="2" y="2" width="796" height="416" fill="#f1f5f9" stroke="#8994a3" '
        'stroke-width="3" stroke-dasharray="10 6"/>'
        '<text x="400" y="170" font-family="sans-serif" font-size="24" '
        'text-anchor="middle" fill="#334e68">Desenho provisório da rede</text>'
        '<text x="400" y="215" font-family="sans-serif" font-size="20" '
        f'text-anchor="middle" fill="#0b4cb5">{escape(detalhe)}</text>'
        '<text x="400" y="260" font-family="sans-serif" font-size="16" '
        f'text-anchor="middle" fill="#52606d">rótulos em {unidade} · o PNG real virá '
        'de servicos/desenho_rede.py</text>'
        '</svg>'
    )
    return "data:image/svg+xml;base64," + b64encode(svg.encode("utf-8")).decode("ascii")
