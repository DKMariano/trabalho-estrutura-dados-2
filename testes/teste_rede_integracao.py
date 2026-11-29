"""Testes de integração das funcionalidades acrescentadas na Etapa 3.

A suíte exercita as rotas Flask usando ``app.test_client()``. O objetivo é
verificar a integração entre as páginas, os serviços, o Grafo, a Tabela Hash
e a persistência do histórico, sem alterar os arquivos JSON reais do projeto.

Os testes do histórico usam uma cópia temporária de ``historico.json``. Ao
final da classe, os hashes dos JSON reais são comparados com os hashes obtidos
antes da execução, garantindo que os dados da aplicação não foram modificados.
"""

import json
import unittest
from unittest.mock import patch

from app import app, grafo_rede, tabela_paises
from arquivos import persistencia_historico
from dados_site.dados_etapa03 import GrafoDemonstrativo, carregar_rede
from servicos.rede import codigos_paises, sincronizar_grafo
from testes.apoio import apagar, copiar_para_temporario, hashes_reais


class TesteRedeIntegracao(unittest.TestCase):
    """Testa a integração entre as rotas, os serviços, o Grafo e o histórico."""

    @classmethod
    def setUpClass(cls):
        """Ativa o modo de testes e registra os hashes iniciais dos arquivos JSON reais."""
        app.config.update(TESTING=True)
        cls.hashes_antes = hashes_reais()

    @classmethod
    def tearDownClass(cls):
        """Verifica se os arquivos JSON reais permaneceram inalterados após os testes."""
        assert cls.hashes_antes == hashes_reais(), (
            "Um JSON real foi alterado pelos testes."
        )

    def setUp(self):
        """Prepara o cliente Flask e uma cópia temporária do histórico para cada teste."""
        self.pasta, _, _ = copiar_para_temporario()
        self.historico = self.pasta / "historico.json"
        self.patch_historico = patch.object(
            persistencia_historico,
            "CAMINHO_HISTORICO",
            self.historico,
        )
        self.patch_historico.start()
        self.cliente = app.test_client()

    def tearDown(self):
        """Restaura o caminho original do histórico e remove os arquivos temporários."""
        self.patch_historico.stop()
        apagar(self.pasta)

    def quantidade_historico(self):
        """Retorna a quantidade de consultas registradas na cópia temporária do histórico."""
        dados = json.loads(self.historico.read_text(encoding="utf-8"))
        return len(dados)

    # ------------------------------------------------------------------
    # Página Rede: execução dos três algoritmos disponibilizados ao admin
    # ------------------------------------------------------------------

    def test_pagina_rede_executa_bfs(self):
        """Verifica se a página Rede executa a busca em largura a partir do Brasil."""
        resposta = self.cliente.get("/admin/rede?algoritmo=bfs&origem=BR")

        self.assertEqual(200, resposta.status_code)
        self.assertIn(
            "Rede internacional do DGB SIM",
            resposta.get_data(as_text=True),
        )

    def test_pagina_rede_executa_dfs(self):
        """Verifica se a página Rede executa a busca em profundidade e exibe a ordem de visita."""
        resposta = self.cliente.get("/admin/rede?algoritmo=dfs&origem=BR")

        self.assertEqual(200, resposta.status_code)
        self.assertIn("Ordem de visita", resposta.get_data(as_text=True))

    def test_pagina_rede_executa_dijkstra(self):
        """Verifica se o Dijkstra encontra a rota BR–PT–ES–IT com 145 ms de latência."""
        resposta = self.cliente.get(
            "/admin/rede?algoritmo=dijkstra&origem=BR&destino=IT"
        )
        texto = resposta.get_data(as_text=True)

        self.assertEqual(200, resposta.status_code)
        self.assertIn("145 ms", texto)

    # ------------------------------------------------------------------
    # Página Grafo: desenho e instrumentação das execuções
    # ------------------------------------------------------------------

    def test_pagina_grafo_exibe_imagem(self):
        """Verifica se a página Grafo é carregada e exibe a imagem da rede internacional."""
        resposta = self.cliente.get("/admin/grafo")

        self.assertEqual(200, resposta.status_code)
        self.assertIn(
            "Rede internacional do DGB SIM",
            resposta.get_data(as_text=True),
        )

    def test_instrumentacao_aumenta_depois_de_bfs(self):
        """Verifica se uma execução de BFS incrementa o contador da instrumentação do Grafo."""
        antes = sum(
            item["execucoes"]
            for item in grafo_rede.metricas()["algoritmos"]
        )

        self.cliente.get("/admin/rede?algoritmo=bfs&origem=BR")

        depois = sum(
            item["execucoes"]
            for item in grafo_rede.metricas()["algoritmos"]
        )
        self.assertEqual(antes + 1, depois)

    def test_validacao_do_servico_nao_conta_como_falha_do_grafo(self):
        """Verifica se uma entrada barrada pelo serviço não conta como falha do Grafo."""
        falhas_antes = sum(
            item["falhas"]
            for item in grafo_rede.metricas()["algoritmos"]
        )

        resposta = self.cliente.get(
            "/admin/rede?algoritmo=bfs&origem=XX"
        )

        falhas_depois = sum(
            item["falhas"]
            for item in grafo_rede.metricas()["algoritmos"]
        )
        self.assertEqual(200, resposta.status_code)
        self.assertIn(
            "País não cadastrado",
            resposta.get_data(as_text=True),
        )
        self.assertEqual(falhas_antes, falhas_depois)

    # ------------------------------------------------------------------
    # Consulta integrada: cliente, cobertura e rota de menor latência
    # ------------------------------------------------------------------

    def test_consulta_integrada_padrao(self):
        """Verifica se a consulta padrão apresenta a rota BR–PT–ES–IT e o total de 145 ms."""
        resposta = self.cliente.get("/admin/consulta")
        texto = resposta.get_data(as_text=True)

        self.assertEqual(200, resposta.status_code)
        for trecho in ("Brasil", "Portugal", "Espanha", "Itália", "145 ms"):
            self.assertIn(trecho, texto)

    def test_consulta_integrada_destino_nao_autorizado(self):
        """Verifica se a consulta informa quando o destino não é autorizado pelo plano."""
        resposta = self.cliente.get(
            "/admin/consulta?cliente=1001&origem=BR&destino=IT"
        )

        self.assertIn(
            "Destino não autorizado pelo plano",
            resposta.get_data(as_text=True),
        )

    # ------------------------------------------------------------------
    # Minha conectividade: PRG, critérios e gravação do histórico
    # ------------------------------------------------------------------

    def _post_conectividade(self, criterio, destino="GB"):
        """Envia a consulta de conectividade de CN ao destino informado usando o critério recebido."""
        return self.cliente.post(
            "/cliente/3/minha-conectividade",
            data={
                "origem": "CN",
                "destino": destino,
                "criterio": criterio,
            },
            follow_redirects=False,
        )

    def test_conectividade_por_latencia_usa_prg(self):
        """Verifica o PRG e os totais da rota CN–GB otimizada por menor latência."""
        resposta = self._post_conectividade("menor_latencia")

        self.assertEqual(302, resposta.status_code)
        self.assertIn("?consulta=", resposta.headers["Location"])

        # O GET após o redirecionamento deve recuperar a consulta já gravada.
        pagina = self.cliente.get(resposta.headers["Location"])
        texto = pagina.get_data(as_text=True)
        self.assertIn("172 ms", texto)
        self.assertIn("45,69 UC", texto)

    def test_conectividade_por_custo(self):
        """Verifica os totais da rota CN–GB otimizada por menor custo."""
        resposta = self._post_conectividade("menor_custo")
        pagina = self.cliente.get(resposta.headers["Location"])
        texto = pagina.get_data(as_text=True)

        self.assertIn("37,81 UC", texto)
        self.assertIn("178 ms", texto)

    def test_repetir_get_nao_duplica_historico(self):
        """Verifica se repetir o GET do resultado não duplica o registro no histórico."""
        resposta = self._post_conectividade("menor_latencia")
        quantidade = self.quantidade_historico()

        # Duas leituras do mesmo resultado simulam atualizações da página.
        self.cliente.get(resposta.headers["Location"])
        self.cliente.get(resposta.headers["Location"])

        self.assertEqual(quantidade, self.quantidade_historico())

    def test_criterio_ausente_nao_grava(self):
        """Verifica se uma consulta sem critério não cria registro no histórico."""
        antes = self.quantidade_historico()
        resposta = self.cliente.post(
            "/cliente/3/minha-conectividade",
            data={"origem": "CN", "destino": "GB"},
        )

        self.assertEqual(200, resposta.status_code)
        self.assertEqual(antes, self.quantidade_historico())

    def test_criterio_invalido_nao_grava(self):
        """Verifica se um critério inválido é rejeitado sem alterar o histórico."""
        antes = self.quantidade_historico()
        resposta = self._post_conectividade("qualquer")

        self.assertEqual(200, resposta.status_code)
        self.assertEqual(antes, self.quantidade_historico())

    def test_destino_sem_cobertura_nao_grava(self):
        """Verifica se um destino não coberto pelo plano não gera registro no histórico."""
        antes = self.quantidade_historico()
        resposta = self._post_conectividade(
            "menor_latencia",
            destino="JP",
        )

        self.assertEqual(200, resposta.status_code)
        self.assertEqual(antes, self.quantidade_historico())

    def test_origem_igual_destino_nao_grava(self):
        """Verifica se uma rota trivial, com origem igual ao destino, não é gravada."""
        antes = self.quantidade_historico()
        resposta = self.cliente.post(
            "/cliente/3/minha-conectividade",
            data={
                "origem": "GB",
                "destino": "GB",
                "criterio": "menor_latencia",
            },
        )

        self.assertEqual(200, resposta.status_code)
        self.assertEqual(antes, self.quantidade_historico())

    def test_registro_de_outro_cliente_nao_e_exibido(self):
        """Verifica se um cliente não consegue visualizar uma consulta registrada por outro."""
        resposta = self._post_conectividade("menor_latencia")
        consulta = (
            resposta.headers["Location"]
            .split("consulta=")[1]
            .split("#")[0]
        )

        pagina = self.cliente.get(
            f"/cliente/1001/minha-conectividade?consulta={consulta}"
        )

        self.assertNotIn(
            "Consulta registrada em",
            pagina.get_data(as_text=True),
        )

    # ------------------------------------------------------------------
    # Sincronização entre a Tabela Hash de países e os vértices do Grafo
    # ------------------------------------------------------------------

    def test_sincronizacao_cria_vertice_isolado(self):
        """Verifica se um país recém-cadastrado entra no Grafo como vértice isolado."""
        # Usa uma TabelaHash independente para não alterar a tabela da aplicação.
        tabela = type(tabela_paises)()
        for codigo, dados in tabela_paises.listar():
            tabela.inserir(codigo, **dados)

        tabela.inserir(
            "ZZ",
            "País de teste",
            "Europa",
            "Operadora Teste",
            "5G",
        )

        grafo = GrafoDemonstrativo()
        grafo.carregar(
            carregar_rede()["conexoes"],
            codigos_paises(tabela),
        )
        sincronizar_grafo(grafo, tabela)

        self.assertTrue(grafo.contem("ZZ"))
        self.assertIn("ZZ", grafo.estatisticas()["paises_isolados"])

    def test_sincronizacao_ignora_conexoes_de_pais_excluido(self):
        """Verifica se as conexões de um país excluído são ignoradas durante a sincronização."""
        # A cópia da Tabela Hash é criada sem BR para simular sua exclusão.
        tabela = type(tabela_paises)()
        for codigo, dados in tabela_paises.listar():
            if codigo != "BR":
                tabela.inserir(codigo, **dados)

        grafo = GrafoDemonstrativo()
        grafo.carregar(
            carregar_rede()["conexoes"],
            codigos_paises(tabela),
        )
        sincronizar_grafo(grafo, tabela)

        self.assertFalse(grafo.contem("BR"))
        self.assertTrue(
            any("BR" in item for item in grafo.conexoes_ignoradas)
        )


if __name__ == "__main__":
    unittest.main()