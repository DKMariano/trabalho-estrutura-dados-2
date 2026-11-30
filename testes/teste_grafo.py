"""
Testes da rede internacional: persistência (rede.json), classe Grafo e desenho.

Nenhum teste grava nos JSON reais. O rede.json real só é lido; os testes de
persistência com arquivos inválidos usam pastas temporárias. Os 21 países da
rede real são tirados dos extremos das conexões, sem depender do paises.json.
"""

import base64
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from arquivos.persistencia_rede import carregar_rede
from dados_site.posicoes_rede import POSICOES
from estruturas.grafo import Grafo
from servicos.desenho_rede import desenhar, posicoes_para_desenho

TRACO = "\u2013"
PREFIXO_PNG = "data:image/png;base64,"
ASSINATURA_PNG = b"\x89PNG\r\n\x1a\n"


def conexao(origem, destino, ms=10, uc="1.00", km=100):
    """Monta uma conexão no formato do rede.json."""
    return {"origem": origem, "destino": destino, "distancia_km": km,
            "latencia_ms": ms, "custo_uc": Decimal(uc)}


def codigos_das_conexoes(conexoes):
    """Códigos de país que aparecem como extremo de alguma conexão."""
    return sorted({c for x in conexoes for c in (x["origem"], x["destino"])})


def grafo_real():
    """Grafo carregado com o rede.json real. Devolve (grafo, conexoes, codigos)."""
    conexoes = carregar_rede()["conexoes"]
    codigos = codigos_das_conexoes(conexoes)
    grafo = Grafo()
    grafo.carregar(conexoes, codigos)
    return grafo, conexoes, codigos


def grafo_pequeno(conexoes):
    """Grafo carregado só com as conexões recebidas."""
    grafo = Grafo()
    grafo.carregar(conexoes, codigos_das_conexoes(conexoes))
    return grafo


class TestePersistenciaRede(unittest.TestCase):
    """carregar_rede(): leitura do rede.json e erros de arquivo inválido."""

    def test_rede_real_tem_26_conexoes_com_tipos_corretos(self):
        """Custo vem como Decimal; latência e distância como inteiros."""
        conexoes = carregar_rede()["conexoes"]
        self.assertEqual(len(conexoes), 26)
        for item in conexoes:
            self.assertIsInstance(item["custo_uc"], Decimal)
            self.assertIsInstance(item["latencia_ms"], int)
            self.assertIsInstance(item["distancia_km"], int)

    def test_arquivo_inexistente_gera_oserror(self):
        """Arquivo que não existe lança OSError."""
        with tempfile.TemporaryDirectory() as pasta:
            with self.assertRaises(OSError):
                carregar_rede(Path(pasta) / "nao_existe.json")

    def test_conteudos_invalidos_geram_valueerror(self):
        """JSON malformado, raiz que não é objeto e 'conexoes' ausente."""
        casos = {
            "malformado": "{ isto nao é json",
            "raiz_lista": "[1, 2, 3]",
            "sem_conexoes": json.dumps({"descricao": "sem conexoes"}),
        }
        with tempfile.TemporaryDirectory() as pasta:
            for nome, texto in casos.items():
                caminho = Path(pasta) / f"{nome}.json"
                caminho.write_text(texto, encoding="utf-8")
                with self.subTest(caso=nome):
                    with self.assertRaises(ValueError):
                        carregar_rede(caminho)


class TesteCargaEValidacao(unittest.TestCase):
    """Carga do Grafo e rejeição de conexões inválidas."""

    def test_rede_real_tem_21_vertices_26_conexoes_e_e_conexa(self):
        """A rede do rede.json forma um grafo conexo."""
        grafo, _, _ = grafo_real()
        estatisticas = grafo.estatisticas()
        self.assertEqual(estatisticas["paises"], 21)
        self.assertEqual(estatisticas["conexoes"], 26)
        self.assertEqual(estatisticas["isolados"], 0)
        self.assertEqual(grafo.bfs("BR")["visitados"], 21)

    def test_disponivel_so_depois_da_carga_sem_erro(self):
        """Antes da carga não está disponível; depois, sim, e erro fica None."""
        grafo = Grafo()
        self.assertFalse(grafo.disponivel)
        grafo.carregar([conexao("A", "B")], ["A", "B"])
        self.assertTrue(grafo.disponivel)
        self.assertIsNone(grafo.erro)

    def test_campo_ausente_ou_nulo_e_rejeitado(self):
        """Cada campo obrigatório ausente ou None gera ValueError."""
        for campo in ("origem", "destino", "distancia_km", "latencia_ms", "custo_uc"):
            for modo in ("ausente", "nulo"):
                item = conexao("A", "B")
                if modo == "ausente":
                    del item[campo]
                else:
                    item[campo] = None
                with self.subTest(campo=campo, modo=modo):
                    with self.assertRaises(ValueError):
                        Grafo().carregar([item], ["A", "B"])

    def test_pesos_e_distancia_zero_ou_negativos_sao_rejeitados(self):
        """latencia_ms, custo_uc e distancia_km precisam ser maiores que zero."""
        valores = {"latencia_ms": (0, -5),
                   "custo_uc": (Decimal("0"), Decimal("-1.50")),
                   "distancia_km": (0, -100)}
        for campo, invalidos in valores.items():
            for valor in invalidos:
                item = conexao("A", "B")
                item[campo] = valor
                with self.subTest(campo=campo, valor=valor):
                    with self.assertRaises(ValueError) as contexto:
                        Grafo().carregar([item], ["A", "B"])
                    self.assertIn(campo, str(contexto.exception))

    def test_laco_e_rejeitado(self):
        """Conexão de um país com ele mesmo gera ValueError."""
        with self.assertRaises(ValueError):
            Grafo().carregar([conexao("A", "A")], ["A"])

    def test_conexao_duplicada_e_rejeitada_em_qualquer_ordem(self):
        """O par A–B repetido, igual ou invertido, gera ValueError."""
        for repetida in (conexao("A", "B"), conexao("B", "A")):
            with self.subTest(repetida=(repetida["origem"], repetida["destino"])):
                with self.assertRaises(ValueError):
                    Grafo().carregar([conexao("A", "B"), repetida], ["A", "B"])

    def test_mensagem_lista_todos_os_problemas(self):
        """Duas conexões ruins aparecem juntas na mesma mensagem."""
        ruins = [conexao("XA", "XB", ms=0), conexao("XC", "XD", uc="-1")]
        with self.assertRaises(ValueError) as contexto:
            Grafo().carregar(ruins, ["XA", "XB", "XC", "XD"])
        mensagem = str(contexto.exception)
        for esperado in ("XA", "XC", "latencia_ms", "custo_uc"):
            self.assertIn(esperado, mensagem)

    def test_falha_na_carga_preserva_o_estado_anterior(self):
        """Carga inválida não desmonta o Grafo que já estava carregado."""
        grafo, _, codigos = grafo_real()
        with self.assertRaises(ValueError):
            grafo.carregar([conexao("BR", "BR")], codigos)
        self.assertTrue(grafo.disponivel)
        self.assertEqual(grafo.estatisticas()["conexoes"], 26)
        self.assertEqual(grafo.menor_caminho("BR", "IT")["latencia_total_ms"], 145)


class TesteBuscasEmLargura(unittest.TestCase):
    """BFS e DFS sobre a rede real."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, self.codigos = grafo_real()

    def conferir_percurso(self, resultado, origem):
        """Regras comuns: 21 visitados, sem repetição, começando pela origem."""
        ordem = resultado["ordem"]
        self.assertEqual(len(ordem), 21)
        self.assertEqual(set(ordem), set(self.codigos))
        self.assertEqual(ordem[0], origem)
        self.assertEqual(resultado["visitados"], 21)

        arestas = resultado["arestas_percorridas"]
        predecessores = resultado["predecessores"]
        self.assertEqual(len(arestas), resultado["visitados"] - 1)
        self.assertEqual(set(predecessores), set(ordem) - {origem})
        for pai, filho in arestas:
            self.assertEqual(predecessores[filho], pai)
            self.assertLess(ordem.index(pai), ordem.index(filho))

    def test_bfs_visita_os_21_paises_a_partir_de_cada_origem(self):
        """Vale para qualquer origem; os níveis juntos reproduzem a ordem."""
        for origem in self.codigos:
            with self.subTest(origem=origem):
                resultado = self.grafo.bfs(origem)
                self.conferir_percurso(resultado, origem)
                nivel_de = {c: n for n, lista in resultado["niveis"] for c in lista}
                junto = [c for _, lista in resultado["niveis"] for c in lista]
                self.assertEqual(junto, resultado["ordem"])
                for pai, filho in resultado["arestas_percorridas"]:
                    self.assertEqual(nivel_de[filho], nivel_de[pai] + 1)

    def test_bfs_a_partir_do_brasil(self):
        """Ordem e primeiros níveis esperados, com vizinhos em ordem alfabética."""
        resultado = self.grafo.bfs("BR")
        self.assertEqual(resultado["algoritmo"], "bfs")
        self.assertEqual(resultado["ordem"][:7],
                         ["BR", "CL", "PT", "UY", "PA", "ES", "GB"])
        self.assertEqual(resultado["niveis"][:3],
                         [[0, ["BR"]], [1, ["CL", "PT", "UY"]], [2, ["PA", "ES", "GB"]]])

    def test_dfs_visita_os_21_paises_a_partir_de_cada_origem(self):
        """DFS não tem níveis, mas cumpre as mesmas regras de percurso."""
        for origem in self.codigos:
            with self.subTest(origem=origem):
                resultado = self.grafo.dfs(origem)
                self.assertEqual(resultado["algoritmo"], "dfs")
                self.assertNotIn("niveis", resultado)
                self.conferir_percurso(resultado, origem)

    def test_ordem_e_deterministica(self):
        """Duas execuções seguidas dão exatamente o mesmo resultado."""
        self.assertEqual(self.grafo.bfs("BR"), self.grafo.bfs("BR"))
        self.assertEqual(self.grafo.dfs("BR"), self.grafo.dfs("BR"))

    def test_origem_inexistente_gera_valueerror(self):
        """País fora do Grafo não pode ser origem."""
        with self.assertRaises(ValueError):
            self.grafo.bfs("XX")
        with self.assertRaises(ValueError):
            self.grafo.dfs("XX")


class TesteMenorCaminho(unittest.TestCase):
    """Dijkstra por latência e por custo."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, _ = grafo_real()

    def test_brasil_para_italia_por_latencia(self):
        """Referência da apresentação: 145 ms por BR, PT, ES, IT."""
        rota = self.grafo.menor_caminho("BR", "IT", "menor_latencia")
        self.assertEqual(rota["caminho"], ["BR", "PT", "ES", "IT"])
        self.assertEqual(rota["latencia_total_ms"], 145)
        self.assertEqual(rota["saltos"], 3)

    def test_china_para_reino_unido_por_latencia(self):
        """172 ms e 45,69 UC pela rota do norte."""
        rota = self.grafo.menor_caminho("CN", "GB", "menor_latencia")
        self.assertEqual(rota["latencia_total_ms"], 172)
        self.assertEqual(rota["custo_total_uc"], Decimal("45.69"))
        self.assertEqual(rota["criterio"], "menor_latencia")

    def test_china_para_reino_unido_por_custo(self):
        """37,81 UC e 178 ms por CN, IN, IT, GB."""
        rota = self.grafo.menor_caminho("CN", "GB", "menor_custo")
        self.assertEqual(rota["caminho"], ["CN", "IN", "IT", "GB"])
        self.assertEqual(rota["custo_total_uc"], Decimal("37.81"))
        self.assertEqual(rota["latencia_total_ms"], 178)
        self.assertEqual(rota["criterio"], "menor_custo")

    def test_trechos_sao_consistentes_com_o_caminho(self):
        """Trechos no sentido do percurso, com acumulados que fecham nos totais."""
        for criterio in ("menor_latencia", "menor_custo"):
            rota = self.grafo.menor_caminho("CN", "GB", criterio)
            trechos = rota["trechos"]
            self.assertEqual(len(trechos), rota["saltos"])
            latencia, custo = 0, Decimal("0.00")
            for indice, trecho in enumerate(trechos):
                self.assertEqual(trecho["origem"], rota["caminho"][indice])
                self.assertEqual(trecho["destino"], rota["caminho"][indice + 1])
                latencia += trecho["latencia_ms"]
                custo += trecho["custo_uc"]
                self.assertEqual(trecho["latencia_acumulada_ms"], latencia)
                self.assertEqual(trecho["custo_acumulado_uc"], custo)
            self.assertEqual(latencia, rota["latencia_total_ms"])
            self.assertEqual(custo, rota["custo_total_uc"])
            self.assertEqual(sum(t["distancia_km"] for t in trechos),
                             rota["distancia_total_km"])

    def test_caminho_de_ida_e_volta_tem_os_mesmos_totais(self):
        """O Grafo não é direcionado: a volta custa o mesmo."""
        ida = self.grafo.menor_caminho("BR", "JP", "menor_custo")
        volta = self.grafo.menor_caminho("JP", "BR", "menor_custo")
        self.assertEqual(ida["custo_total_uc"], volta["custo_total_uc"])
        self.assertEqual(ida["caminho"], list(reversed(volta["caminho"])))

    def test_criterios_escolhem_caminhos_diferentes(self):
        """A–B–C é mais rápido; A–C direto é mais barato."""
        grafo = grafo_pequeno([conexao("A", "B", ms=10, uc="10.00"),
                               conexao("B", "C", ms=10, uc="10.00"),
                               conexao("A", "C", ms=50, uc="5.00")])
        por_latencia = grafo.menor_caminho("A", "C", "menor_latencia")
        por_custo = grafo.menor_caminho("A", "C", "menor_custo")
        self.assertEqual(por_latencia["caminho"], ["A", "B", "C"])
        self.assertEqual(por_latencia["latencia_total_ms"], 20)
        self.assertEqual(por_custo["caminho"], ["A", "C"])
        self.assertEqual(por_custo["custo_total_uc"], Decimal("5.00"))

    def test_somas_de_custo_sao_exatas_em_decimal(self):
        """0,10 + 0,20 dá exatamente 0,30, sem erro de ponto flutuante."""
        grafo = grafo_pequeno([conexao("A", "B", uc="0.10"),
                               conexao("B", "C", uc="0.20")])
        rota = grafo.menor_caminho("A", "C", "menor_custo")
        self.assertIsInstance(rota["custo_total_uc"], Decimal)
        self.assertEqual(rota["custo_total_uc"], Decimal("0.30"))
        self.assertEqual(str(rota["custo_total_uc"]), "0.30")

    def test_origem_igual_ao_destino_e_trivial(self):
        """Um país só, 0 saltos, sem trechos, 0 ms e 0,00 UC."""
        rota = self.grafo.menor_caminho("BR", "BR")
        self.assertEqual(rota["caminho"], ["BR"])
        self.assertEqual(rota["saltos"], 0)
        self.assertEqual(rota["trechos"], [])
        self.assertEqual(rota["latencia_total_ms"], 0)
        self.assertEqual(str(rota["custo_total_uc"]), "0.00")

    def test_sem_caminho_devolve_none(self):
        """Grafo desconexo: A e D não se alcançam."""
        grafo = grafo_pequeno([conexao("A", "B"), conexao("C", "D")])
        self.assertIsNone(grafo.menor_caminho("A", "D"))
        self.assertIsNone(grafo.menor_caminho("A", "D", "menor_custo"))

    def test_criterio_invalido_e_pais_fora_do_grafo_geram_valueerror(self):
        """Entradas inválidas não devolvem None: lançam ValueError."""
        with self.assertRaises(ValueError):
            self.grafo.menor_caminho("BR", "IT", "mais_bonito")
        with self.assertRaises(ValueError):
            self.grafo.menor_caminho("XX", "IT")
        with self.assertRaises(ValueError):
            self.grafo.menor_caminho("BR", "XX")


class TesteSincronizacao(unittest.TestCase):
    """Vértices vêm da Tabela Hash; conexões de país ausente são ignoradas."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, self.codigos = grafo_real()

    def test_pais_novo_vira_vertice_isolado(self):
        """Cadastrar um país cria um vértice sem conexões."""
        self.grafo.sincronizar(self.codigos + ["ZZ"])
        estatisticas = self.grafo.estatisticas()
        self.assertTrue(self.grafo.contem("ZZ"))
        self.assertEqual(estatisticas["paises"], 22)
        self.assertEqual(estatisticas["isolados"], 1)
        self.assertEqual(estatisticas["paises_isolados"], ["ZZ"])
        self.assertEqual(self.grafo.lista_adjacencia()["ZZ"], [])
        self.assertEqual(estatisticas["conexoes"], 26)

    def test_pais_excluido_tem_as_conexoes_ignoradas(self):
        """Sem PT, as três conexões dele vão para conexoes_ignoradas."""
        self.grafo.sincronizar([c for c in self.codigos if c != "PT"])
        esperado = {f"BR{TRACO}PT", f"PT{TRACO}ES", f"PT{TRACO}GB"}
        self.assertEqual(set(self.grafo.conexoes_ignoradas), esperado)
        self.assertEqual(len(self.grafo.conexoes_ignoradas), 3)
        self.assertFalse(self.grafo.contem("PT"))
        estatisticas = self.grafo.estatisticas()
        self.assertEqual(estatisticas["paises"], 20)
        self.assertEqual(estatisticas["conexoes"], 23)
        self.assertEqual(set(estatisticas["conexoes_ignoradas"]), esperado)

    def test_voltar_a_incluir_o_pais_restaura_as_conexoes(self):
        """A lista de ignoradas é refeita a cada sincronização."""
        self.grafo.sincronizar([c for c in self.codigos if c != "PT"])
        self.grafo.sincronizar(self.codigos)
        self.assertEqual(self.grafo.conexoes_ignoradas, [])
        self.assertEqual(self.grafo.estatisticas()["conexoes"], 26)

    def test_sincronizar_nao_zera_as_metricas(self):
        """A instrumentação continua contando depois de sincronizar."""
        self.grafo.bfs("BR")
        self.grafo.sincronizar(self.codigos + ["ZZ"])
        bfs = {a["algoritmo"]: a for a in self.grafo.metricas()["algoritmos"]}["bfs"]
        self.assertEqual(bfs["execucoes"], 1)


class TesteRepresentacao(unittest.TestCase):
    """Lista de adjacência e estatísticas."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, _ = grafo_real()

    def test_lista_de_adjacencia_e_simetrica_e_ordenada(self):
        """Cada conexão aparece nas duas pontas, com os mesmos pesos."""
        adjacencia = self.grafo.lista_adjacencia()
        self.assertEqual(list(adjacencia), sorted(adjacencia))
        for codigo, vizinhos in adjacencia.items():
            nomes = [v["vizinho"] for v in vizinhos]
            self.assertEqual(nomes, sorted(nomes))
            for item in vizinhos:
                self.assertIsInstance(item["custo_uc"], Decimal)
                volta = {v["vizinho"]: v for v in adjacencia[item["vizinho"]]}[codigo]
                self.assertEqual(volta["latencia_ms"], item["latencia_ms"])
                self.assertEqual(volta["custo_uc"], item["custo_uc"])

    def test_estatisticas_da_rede_real(self):
        """21 países, 26 conexões, nenhum isolado e Reino Unido com mais conexões."""
        estatisticas = self.grafo.estatisticas()
        self.assertEqual(estatisticas["paises"], 21)
        self.assertEqual(estatisticas["conexoes"], 26)
        self.assertEqual(estatisticas["isolados"], 0)
        self.assertEqual(estatisticas["maior_grau"], 4)
        self.assertEqual(estatisticas["paises_maior_grau"], ["GB"])
        self.assertEqual(sum(estatisticas["graus"].values()), 52)


class TesteInstrumentacao(unittest.TestCase):
    """metricas(): contadores por algoritmo e últimas execuções."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, self.codigos = grafo_real()

    def por_algoritmo(self):
        """Contadores indexados pelo nome do algoritmo."""
        return {a["algoritmo"]: a for a in self.grafo.metricas()["algoritmos"]}

    def test_conta_execucoes_sucessos_e_falhas(self):
        """Só ValueError conta como falha; 'sem caminho' é sucesso."""
        desconexo = grafo_pequeno([conexao("A", "B"), conexao("C", "D")])
        self.grafo.bfs("BR")
        self.grafo.bfs("PT")
        self.grafo.dfs("BR")
        self.grafo.menor_caminho("BR", "IT")
        with self.assertRaises(ValueError):
            self.grafo.bfs("XX")
        with self.assertRaises(ValueError):
            self.grafo.menor_caminho("BR", "IT", "mais_bonito")
        desconexo.menor_caminho("A", "D")

        rede = self.por_algoritmo()
        self.assertEqual((rede["bfs"]["execucoes"], rede["bfs"]["sucessos"],
                          rede["bfs"]["falhas"]), (3, 2, 1))
        self.assertEqual((rede["dfs"]["execucoes"], rede["dfs"]["falhas"]), (1, 0))
        self.assertEqual((rede["dijkstra"]["execucoes"], rede["dijkstra"]["sucessos"],
                          rede["dijkstra"]["falhas"]), (2, 1, 1))

        pequeno = {a["algoritmo"]: a for a in desconexo.metricas()["algoritmos"]}
        self.assertEqual((pequeno["dijkstra"]["sucessos"], pequeno["dijkstra"]["falhas"]), (1, 0))

    def test_visitados_do_dijkstra_e_none(self):
        """BFS e DFS informam quantos visitaram; o Dijkstra não."""
        self.grafo.dfs("BR")
        self.grafo.menor_caminho("BR", "IT")
        eventos = {e["algoritmo"]: e for e in self.grafo.metricas()["eventos"]}
        self.assertEqual(eventos["dfs"]["visitados"], 21)
        self.assertIsNone(eventos["dijkstra"]["visitados"])

    def test_guarda_so_os_8_eventos_mais_recentes_primeiro(self):
        """Depois de 12 execuções, restam as 8 últimas, da mais nova para a mais antiga."""
        origens = self.codigos[:12]
        for origem in origens:
            self.grafo.bfs(origem)
        eventos = self.grafo.metricas()["eventos"]
        self.assertEqual(len(eventos), 8)
        self.assertEqual([e["origem"] for e in eventos], list(reversed(origens[-8:])))

    def test_tempos_nao_sao_negativos(self):
        """Tempos médios, máximos e de cada evento são medidos e não negativos."""
        self.grafo.bfs("BR")
        self.grafo.menor_caminho("BR", "IT")
        metricas = self.grafo.metricas()
        for item in metricas["algoritmos"]:
            self.assertGreaterEqual(item["tempo_medio_us"], 0)
            self.assertGreaterEqual(item["tempo_max_us"], 0)
        for evento in metricas["eventos"]:
            self.assertGreaterEqual(evento["tempo_us"], 0)
            for chave in ("hora", "algoritmo", "origem", "destino", "resultado", "sucesso"):
                self.assertIn(chave, evento)


class TesteDesenho(unittest.TestCase):
    """desenhar(): imagem PNG em data URI, sem tocar em arquivos."""

    def setUp(self):
        """Carrega a rede real."""
        self.grafo, _, self.codigos = grafo_real()

    def conferir_png(self, imagem):
        """A data URI decodifica para bytes com a assinatura de um PNG."""
        self.assertIsInstance(imagem, str)
        self.assertTrue(imagem.startswith(PREFIXO_PNG))
        bytes_png = base64.b64decode(imagem[len(PREFIXO_PNG):])
        self.assertTrue(bytes_png.startswith(ASSINATURA_PNG))
        return bytes_png

    def test_rede_completa(self):
        """Sem destaque, devolve um PNG válido."""
        self.conferir_png(desenhar(self.grafo))

    def test_destaque_de_vertices_e_arestas_muda_a_imagem(self):
        """Aceita pares em qualquer ordem e altera o desenho."""
        base = self.conferir_png(desenhar(self.grafo))
        destacada = self.conferir_png(desenhar(
            self.grafo, ["BR", "PT", "ES", "IT"],
            [("BR", "PT"), ["ES", "PT"], ("ES", "IT")],
            origem="BR", destino="IT"))
        self.assertNotEqual(base, destacada)

    def test_rotulos_em_custo(self):
        """peso='custo_uc' também gera um PNG válido, diferente do de latência."""
        rota = self.grafo.menor_caminho("CN", "GB", "menor_custo")
        pares = list(zip(rota["caminho"], rota["caminho"][1:]))
        em_custo = self.conferir_png(desenhar(
            self.grafo, rota["caminho"], pares, origem="CN", destino="GB", peso="custo_uc"))
        em_latencia = self.conferir_png(desenhar(
            self.grafo, rota["caminho"], pares, origem="CN", destino="GB"))
        self.assertNotEqual(em_custo, em_latencia)

    def test_percurso_de_busca_com_todos_os_vertices_destacados(self):
        """Mesmo uso que a página Rede faz com BFS e DFS."""
        busca = self.grafo.bfs("BR")
        self.conferir_png(desenhar(self.grafo, busca["ordem"],
                                   busca["arestas_percorridas"], origem="BR"))

    def test_pais_sem_posicao_nao_quebra_o_desenho(self):
        """Países novos recebem posição de reserva."""
        self.grafo.sincronizar(self.codigos + ["ZZ", "AA"])
        self.conferir_png(desenhar(self.grafo))

    def test_posicoes_de_reserva(self):
        """País com posição fixa não muda; os demais ficam à direita, de cima para baixo."""
        posicoes = posicoes_para_desenho(["ZZ", "BR", "AA"])
        self.assertEqual(posicoes["BR"], POSICOES["BR"])
        maior_x = max(x for x, _ in POSICOES.values())
        self.assertGreater(posicoes["AA"][0], maior_x)
        self.assertEqual(posicoes["AA"][0], posicoes["ZZ"][0])
        self.assertGreater(posicoes["AA"][1], posicoes["ZZ"][1])

    def test_posicoes_fixas_cobrem_os_21_paises_da_rede(self):
        """Todo país da rede real tem posição fixa no desenho."""
        self.assertEqual(set(self.codigos), set(POSICOES))


if __name__ == "__main__":
    unittest.main()
