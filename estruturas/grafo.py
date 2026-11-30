"""
DGB SIM — Grafo da rede internacional (Etapa 3).

A classe Grafo é um adaptador da biblioteca igraph: os países são os vértices,
as conexões do rede.json são as arestas e os pesos são a latência (ms) e o
custo (UC). O grafo não é direcionado.

A busca em largura (BFS), a busca em profundidade (DFS) e o menor caminho
(Dijkstra) são executados pelo igraph. A classe cuida do que é do projeto:
validar as conexões, montar os vértices a partir da Tabela Hash, devolver os
resultados no formato que as telas esperam, somar a rota em Decimal e medir
a execução de cada algoritmo.

Esta classe não depende do Flask, do Matplotlib nem de nenhuma outra camada.
"""

import math
import time
import warnings
from datetime import datetime
from decimal import Decimal

import igraph as ig


class Grafo:
    """Grafo ponderado e não direcionado da rede internacional."""

    # Critério escolhido pelo usuário -> atributo da aresta usado como peso.
    CRITERIOS = {"menor_latencia": "latencia_ms", "menor_custo": "custo_uc"}

    # Quantidade de execuções recentes guardadas para exibição.
    MAX_EVENTOS = 8

    # Campos obrigatórios de cada conexão do rede.json.
    CAMPOS = ("origem", "destino", "distancia_km", "latencia_ms", "custo_uc")

    # Algoritmos instrumentados, na ordem em que aparecem nas métricas.
    ALGORITMOS = ("bfs", "dfs", "dijkstra")

    def __init__(self):
        """Cria um grafo vazio, sem conexões carregadas e com as métricas zeradas."""
        self.erro = None
        self.conexoes = []            # conexões válidas lidas do rede.json
        self.conexoes_ignoradas = []  # textos como "BR–PT"
        self.vertices = []            # códigos em ordem alfabética

        self._carregado = False
        self._grafo = ig.Graph(directed=False)
        self._indice = {}             # código -> id do vértice no igraph
        self._dados_por_par = {}      # {frozenset({a, b}): conexão original}

        # Grafo auxiliar só para o DFS (ver sincronizar).
        self._grafo_dfs = ig.Graph(directed=False)
        self._nomes_dfs = []
        self._indice_dfs = {}

        self._contadores = {
            nome: {"execucoes": 0, "sucessos": 0, "falhas": 0,
                   "tempo_total_ns": 0, "tempo_max_ns": 0}
            for nome in self.ALGORITMOS
        }
        self._eventos = []

    @property
    def disponivel(self):
        """True se as conexões foram carregadas e não há erro registrado."""
        return self._carregado and self.erro is None

    @property
    def grafo_igraph(self):
        """
        Devolve o objeto ig.Graph montado (vértices com o atributo "name";
        arestas com "latencia_ms" e "custo_uc"). Serve para o desenho da rede
        e não deve ser alterado por quem o usa.
        """
        return self._grafo

    # ------------------------------------------------------------------
    # Carga e sincronização
    # ------------------------------------------------------------------

    def carregar(self, conexoes, codigos_paises):
        """
        Valida as conexões do rede.json e monta o grafo.

        Recebe a lista de conexões (dicionários com origem, destino,
        distancia_km, latencia_ms e custo_uc) e os códigos dos países
        cadastrados na Tabela Hash.

        Todas as conexões são conferidas antes de qualquer alteração. Se
        houver problema, lança um único ValueError com a lista completa e o
        estado anterior do grafo continua intacto. Conexão que aponta para um
        país que não está em codigos_paises não é inválida: ela é ignorada na
        sincronização.
        """
        problemas, normalizadas = self._validar_conexoes(conexoes)
        if problemas:
            raise ValueError(" ".join(problemas))

        self.conexoes = normalizadas
        self._carregado = True
        self.sincronizar(codigos_paises)

    def sincronizar(self, codigos_paises):
        """
        Remonta os vértices e as arestas a partir dos países cadastrados.

        Os vértices entram em ordem alfabética, o que torna a ordem de visita
        do BFS e do DFS sempre a mesma. Só entram as conexões cujos dois
        países existem; as demais vão para conexoes_ignoradas. As métricas de
        execução não são zeradas. Pode ser chamado várias vezes (cadastro e
        exclusão de país): o grafo é refeito do zero a cada chamada.
        """
        vertices = sorted(set(codigos_paises))
        indice = {codigo: posicao for posicao, codigo in enumerate(vertices)}

        aceitas = []
        ignoradas = []
        for conexao in self.conexoes:
            origem, destino = conexao["origem"], conexao["destino"]
            if origem in indice and destino in indice:
                aceitas.append(conexao)
            else:
                ignoradas.append(f"{origem}–{destino}")

        # O igraph usa o peso em ponto flutuante só para escolher o caminho.
        # Os totais são calculados depois, com os valores originais.
        grafo = self._montar_igraph(vertices, aceitas, com_pesos=True)

        # O dfs do igraph retira os vizinhos do fim da lista e por isso visita
        # primeiro o vizinho de maior id. Para o DFS visitar os países em ordem
        # alfabética, ele roda num grafo auxiliar com os vértices em ordem
        # decrescente.
        nomes_dfs = list(reversed(vertices))
        grafo_dfs = self._montar_igraph(nomes_dfs, aceitas, com_pesos=False)

        self.vertices = vertices
        self.conexoes_ignoradas = ignoradas
        self._grafo = grafo
        self._indice = indice
        self._dados_por_par = {
            frozenset((c["origem"], c["destino"])): c for c in aceitas
        }
        self._grafo_dfs = grafo_dfs
        self._nomes_dfs = nomes_dfs
        self._indice_dfs = {codigo: posicao for posicao, codigo in enumerate(nomes_dfs)}

    def contem(self, codigo):
        """Diz se o código é um vértice do grafo."""
        return codigo in self._indice

    def _exigir(self, codigo):
        """Lança ValueError se o código não for um vértice do grafo."""
        if not self.contem(codigo):
            raise ValueError(f"País “{codigo}” não está no Grafo.")

    @staticmethod
    def _montar_igraph(vertices, conexoes, com_pesos):
        """
        Monta um ig.Graph não direcionado.

        Recebe os nomes dos vértices (a posição na lista é o id no igraph),
        as conexões a incluir e se as arestas devem receber os pesos
        latencia_ms e custo_uc. Devolve o ig.Graph pronto.
        """
        posicao = {codigo: numero for numero, codigo in enumerate(vertices)}
        grafo = ig.Graph(n=len(vertices), directed=False)
        if vertices:
            grafo.vs["name"] = list(vertices)

        if conexoes:
            grafo.add_edges([(posicao[c["origem"]], posicao[c["destino"]])
                             for c in conexoes])
            if com_pesos:
                grafo.es["latencia_ms"] = [float(c["latencia_ms"]) for c in conexoes]
                grafo.es["custo_uc"] = [float(c["custo_uc"]) for c in conexoes]

        return grafo

    # ------------------------------------------------------------------
    # Validação das conexões
    # ------------------------------------------------------------------

    @staticmethod
    def _eh_numero(valor):
        """Diz se o valor é um número finito (int, float ou Decimal, nunca bool)."""
        if isinstance(valor, bool):
            return False
        if isinstance(valor, int):
            return True
        if isinstance(valor, float):
            return math.isfinite(valor)
        if isinstance(valor, Decimal):
            return valor.is_finite()
        return False

    @staticmethod
    def _normalizar_numero(valor, como_decimal=False):
        """
        Padroniza um número vindo do arquivo.

        Float vira Decimal pelo texto (Decimal(str(valor))), para não carregar
        a imprecisão do ponto flutuante. Inteiro continua inteiro, exceto
        quando como_decimal é True (o custo é sempre Decimal).
        """
        if isinstance(valor, Decimal):
            return valor
        if isinstance(valor, float):
            return Decimal(str(valor))
        return Decimal(str(valor)) if como_decimal else valor

    def _validar_conexoes(self, conexoes):
        """
        Confere todas as conexões e devolve (problemas, normalizadas).

        problemas é a lista de mensagens em português (vazia se tudo estiver
        certo) e normalizadas é a lista de cópias das conexões com o custo em
        Decimal. Verifica: lista de dicionários, campos ausentes, pesos e
        distância numéricos e maiores que zero, laço (origem igual ao
        destino) e par repetido em qualquer ordem.
        """
        if not isinstance(conexoes, list):
            return ["As conexões devem ser uma lista."], []

        problemas = []
        normalizadas = []
        pares_vistos = set()

        for numero, conexao in enumerate(conexoes, start=1):
            if not isinstance(conexao, dict):
                problemas.append(f"Conexão {numero}: deve ser um objeto com "
                                 f"os campos {', '.join(self.CAMPOS)}.")
                continue

            texto_ok = True
            for campo in ("origem", "destino"):
                valor = conexao.get(campo)
                if not isinstance(valor, str) or not valor.strip():
                    problemas.append(f"Conexão {numero}: {campo} ausente ou "
                                     f"sem código de país.")
                    texto_ok = False

            if texto_ok:
                rotulo = f"Conexão {numero} ({conexao['origem']}–{conexao['destino']})"
            else:
                rotulo = f"Conexão {numero}"

            numeros_ok = True
            for campo in ("distancia_km", "latencia_ms", "custo_uc"):
                valor = conexao.get(campo)
                if valor is None:
                    problemas.append(f"{rotulo}: {campo} ausente.")
                    numeros_ok = False
                elif not self._eh_numero(valor):
                    problemas.append(f"{rotulo}: {campo} deve ser um número.")
                    numeros_ok = False
                elif valor <= 0:
                    problemas.append(f"{rotulo}: {campo} deve ser maior que zero.")
                    numeros_ok = False

            if not texto_ok:
                continue

            if conexao["origem"] == conexao["destino"]:
                problemas.append(f"{rotulo}: origem igual ao destino.")
                continue

            par = frozenset((conexao["origem"], conexao["destino"]))
            if par in pares_vistos:
                problemas.append(f"{rotulo}: conexão repetida.")
                continue
            pares_vistos.add(par)

            if numeros_ok:
                normalizadas.append({
                    "origem": conexao["origem"],
                    "destino": conexao["destino"],
                    "distancia_km": self._normalizar_numero(conexao["distancia_km"]),
                    "latencia_ms": self._normalizar_numero(conexao["latencia_ms"]),
                    "custo_uc": self._normalizar_numero(conexao["custo_uc"], como_decimal=True),
                })

        return problemas, normalizadas

    # ------------------------------------------------------------------
    # Vizinhança e árvores de busca
    # ------------------------------------------------------------------

    def _vizinhos(self, codigo):
        """Devolve os códigos dos vizinhos de um país, em ordem alfabética."""
        ids = self._grafo.neighbors(self._indice[codigo], mode=ig.ALL)
        return sorted(self.vertices[i] for i in ids)

    def _arvore(self, ordem, pai_de):
        """
        Monta predecessores e arestas percorridas a partir da ordem de visita.

        Recebe a ordem de visita e uma função que, dado um país (que não é a
        raiz), devolve o seu predecessor. Devolve (predecessores, arestas),
        com as arestas na ordem em que cada país foi descoberto.
        """
        predecessores = {}
        arestas = []
        for codigo in ordem[1:]:
            pai = pai_de(codigo)
            predecessores[codigo] = pai
            arestas.append([pai, codigo])
        return predecessores, arestas

    # ------------------------------------------------------------------
    # Algoritmos (executados pelo igraph)
    # ------------------------------------------------------------------

    def bfs(self, origem):
        """
        Busca em largura a partir de um país.

        Devolve um dicionário com algoritmo, origem, ordem de visita, niveis
        ([[0, [origem]], [1, [...]], ...]), predecessores (sem a raiz),
        arestas_percorridas ([[pai, filho], ...]) e visitados. Só entram os
        países alcançáveis. Lança ValueError se a origem não estiver no grafo.
        """
        inicio = time.perf_counter_ns()
        try:
            self._exigir(origem)
        except ValueError:
            self._registrar("bfs", origem, None, False, "Origem fora do Grafo", None, inicio)
            raise

        # O igraph devolve (vértices na ordem de visita, posição em que cada
        # camada começa, pais). O vetor de pais é ignorado: o predecessor é
        # calculado abaixo a partir da ordem e das camadas, que têm formato
        # estável entre as versões da biblioteca.
        ids, camadas, _pais = self._grafo.bfs(self._indice[origem], mode=ig.ALL)
        ordem = [self.vertices[i] for i in ids]

        # Se a lista de camadas não trouxer a posição final, ela é acrescentada.
        fronteiras = list(camadas)
        if not fronteiras or fronteiras[-1] != len(ordem):
            fronteiras.append(len(ordem))
        niveis = [[nivel, ordem[comeco:fim]]
                  for nivel, (comeco, fim) in enumerate(zip(fronteiras, fronteiras[1:]))]

        nivel_de = {codigo: nivel for nivel, membros in niveis for codigo in membros}
        posicao = {codigo: numero for numero, codigo in enumerate(ordem)}

        def pai_de(codigo):
            """Devolve o predecessor do país no BFS."""
            # O pai é o primeiro país da camada anterior (na ordem de
            # visita) que seja vizinho do país.
            candidatos = [v for v in self._vizinhos(codigo)
                          if nivel_de.get(v) == nivel_de[codigo] - 1]
            return min(candidatos, key=posicao.__getitem__)

        predecessores, arestas = self._arvore(ordem, pai_de)

        self._registrar("bfs", origem, None, True,
                        f"{len(ordem)} países visitados", len(ordem), inicio)
        return {"algoritmo": "bfs", "origem": origem, "ordem": ordem,
                "niveis": niveis, "predecessores": predecessores,
                "arestas_percorridas": arestas, "visitados": len(ordem)}

    def dfs(self, origem):
        """
        Busca em profundidade a partir de um país.

        Devolve o mesmo formato do BFS, sem a chave niveis. Os vizinhos são
        visitados em ordem alfabética. Lança ValueError se a origem não
        estiver no grafo.
        """
        inicio = time.perf_counter_ns()
        try:
            self._exigir(origem)
        except ValueError:
            self._registrar("dfs", origem, None, False, "Origem fora do Grafo", None, inicio)
            raise

        # O igraph devolve (vértices na ordem de visita, pais). O vetor de pais
        # vem alinhado à ordem de visita e não ao id do vértice; por isso o
        # predecessor também é calculado abaixo, a partir da ordem.
        ids, _pais = self._grafo_dfs.dfs(self._indice_dfs[origem], mode=ig.ALL)
        ordem = [self._nomes_dfs[i] for i in ids]
        posicao = {codigo: numero for numero, codigo in enumerate(ordem)}

        def pai_de(codigo):
            """Devolve o predecessor do país no DFS."""
            # Todo vizinho já visitado ainda está aberto quando o país
            # é descoberto; o pai é o último deles a ter sido visitado.
            anteriores = [v for v in self._vizinhos(codigo)
                          if posicao.get(v, len(ordem)) < posicao[codigo]]
            return max(anteriores, key=posicao.__getitem__)

        predecessores, arestas = self._arvore(ordem, pai_de)

        self._registrar("dfs", origem, None, True,
                        f"{len(ordem)} países visitados", len(ordem), inicio)
        return {"algoritmo": "dfs", "origem": origem, "ordem": ordem,
                "predecessores": predecessores,
                "arestas_percorridas": arestas, "visitados": len(ordem)}

    def menor_caminho(self, origem, destino, criterio="menor_latencia"):
        """
        Menor caminho entre dois países (Dijkstra), pelo critério escolhido.

        Devolve um dicionário com origem, destino, criterio, peso, caminho,
        saltos, trechos, distancia_total_km, latencia_total_ms e
        custo_total_uc (Decimal). Devolve None quando não existe caminho.
        Lança ValueError para critério inválido ou país fora do grafo.
        """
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

        if origem == destino:
            caminho = [origem]
        else:
            caminho = self._caminho_igraph(origem, destino, peso)

        if caminho is None:
            self._registrar("dijkstra", origem, destino, True, "Sem caminho", None, inicio)
            return None

        rota = self._montar_rota(caminho, criterio, peso)
        total = (f"{rota['latencia_total_ms']} ms" if peso == "latencia_ms"
                 else f"{rota['custo_total_uc']} UC")
        self._registrar("dijkstra", origem, destino, True,
                        f"{' → '.join(caminho)} ({total})", None, inicio)
        return rota

    def _caminho_igraph(self, origem, destino, peso):
        """
        Pede ao igraph o caminho de menor peso entre dois países diferentes.

        Devolve a lista de códigos do caminho ou None se o destino não for
        alcançável.
        """
        # Sem arestas o atributo de peso nem existe, e não há caminho possível.
        if self._grafo.ecount() == 0:
            return None

        # Quando não há caminho, o igraph avisa com RuntimeWarning e devolve
        # uma lista vazia; o aviso é silenciado só neste trecho.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            caminhos = self._grafo.get_shortest_paths(
                self._indice[origem], to=self._indice[destino],
                weights=peso, output="vpath")

        if not caminhos or not caminhos[0]:
            return None
        return [self.vertices[i] for i in caminhos[0]]

    def _montar_rota(self, caminho, criterio, peso):
        """
        Monta o resultado do menor caminho.

        Os totais e os acumulados são somados com os valores originais das
        conexões (inteiros e Decimal), nunca com os pesos em ponto flutuante
        do igraph, para o custo da rota sair exato.
        """
        trechos = []
        latencia, custo, distancia = 0, Decimal("0.00"), 0

        for a, b in zip(caminho, caminho[1:]):
            conexao = self._dados_por_par[frozenset((a, b))]
            latencia += conexao["latencia_ms"]
            custo += conexao["custo_uc"]
            distancia += conexao["distancia_km"]
            trechos.append({
                # O trecho segue o sentido do percurso, não o do arquivo.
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

    # ------------------------------------------------------------------
    # Representação e estatísticas
    # ------------------------------------------------------------------

    def lista_adjacencia(self):
        """
        Devolve a lista de adjacência: {codigo: [{"vizinho", "latencia_ms",
        "custo_uc"}, ...]}, com todos os países (isolado = lista vazia) e os
        vizinhos em ordem alfabética. Os valores são os originais do arquivo.
        """
        adjacencia = {}
        for codigo in self.vertices:
            vizinhos = []
            for vizinho in self._vizinhos(codigo):
                conexao = self._dados_por_par[frozenset((codigo, vizinho))]
                vizinhos.append({"vizinho": vizinho,
                                 "latencia_ms": conexao["latencia_ms"],
                                 "custo_uc": conexao["custo_uc"]})
            adjacencia[codigo] = vizinhos
        return adjacencia

    def estatisticas(self):
        """
        Devolve os números da estrutura: paises, conexoes (só as que estão no
        grafo), isolados, paises_isolados, maior_grau, paises_maior_grau,
        graus ({codigo: grau}) e conexoes_ignoradas. As listas de países
        ficam em ordem alfabética.
        """
        graus = dict(zip(self.vertices, self._grafo.degree()))
        maior = max(graus.values(), default=0)
        isolados = [codigo for codigo, grau in graus.items() if grau == 0]
        return {
            "paises": len(self.vertices),
            "conexoes": self._grafo.ecount(),
            "isolados": len(isolados),
            "paises_isolados": isolados,
            "maior_grau": maior,
            "paises_maior_grau": [c for c, g in graus.items() if g == maior] if maior else [],
            "graus": graus,
            "conexoes_ignoradas": list(self.conexoes_ignoradas),
        }

    # ------------------------------------------------------------------
    # Instrumentação
    # ------------------------------------------------------------------

    def metricas(self):
        """
        Devolve as métricas medidas: "algoritmos" (execuções, sucessos, falhas,
        tempo médio e máximo, em microssegundos, de bfs, dfs e dijkstra) e
        "eventos" (as últimas execuções, da mais recente para a mais antiga).
        """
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
        """
        Registra uma execução: atualiza os contadores do algoritmo e guarda o
        evento. O tempo é medido de verdade (perf_counter_ns) desde o início
        do algoritmo, que é recebido em inicio_ns. visitados é None no Dijkstra.
        """
        tempo_ns = time.perf_counter_ns() - inicio_ns
        c = self._contadores[algoritmo]
        c["execucoes"] += 1
        c["sucessos" if sucesso else "falhas"] += 1
        c["tempo_total_ns"] += tempo_ns
        c["tempo_max_ns"] = max(c["tempo_max_ns"], tempo_ns)

        # Mais recente primeiro; só as últimas MAX_EVENTOS ficam guardadas.
        self._eventos.insert(0, {
            "hora": datetime.now().strftime("%H:%M:%S"),
            "algoritmo": algoritmo, "origem": origem, "destino": destino,
            "resultado": resultado, "sucesso": sucesso,
            "visitados": visitados, "tempo_us": round(tempo_ns / 1000, 1),
        })
        del self._eventos[self.MAX_EVENTOS:]
