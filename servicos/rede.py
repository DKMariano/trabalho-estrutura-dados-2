"""
DGB SIM — Serviço da rede internacional (Etapa 3).

Regras de uso do Grafo pelas telas (Planejamento, seção 4.7):
- codigos_paises:    países cadastrados na Tabela Hash (vértices do Grafo);
- executar_busca:    página Rede do admin (BFS, DFS ou Dijkstra por latência);
- calcular_rota:     Consulta integrada e Minha conectividade (Dijkstra pelo
                     critério escolhido), com a ordem de validação da B-07;
- sincronizar_grafo: chamada depois de cadastrar ou excluir país (D-03).

O serviço não executa algoritmo nenhum: só valida, chama a classe Grafo e
prepara o resultado para a tela (mensagem, nomes dos países e desenho).

Decisão de instrumentação: entradas rejeitadas por este serviço não contam
como falhas do Grafo, porque nenhum algoritmo chegou a ser executado. O
contador "Falhas" registra somente chamadas de BFS, DFS ou Dijkstra que
entraram no Grafo e terminaram com erro. Portanto, é válido que permaneça em
zero quando todas as entradas inválidas forem barradas antes da execução.
"""

# Dependência temporária até a integração do desenho definitivo da rede.
from dados_site.dados_etapa03 import desenhar


ALGORITMOS = ("bfs", "dfs", "dijkstra")
CRITERIOS = ("menor_latencia", "menor_custo")

# Mensagens das situações da rota (Planejamento 4.13, B-07).
MENSAGENS = {
    "ok": "Rota encontrada.",
    "trivial": "Origem igual ao destino: 0 saltos, 0 ms, 0,00 UC.",
    "sem_caminho": "Sem caminho. Destino autorizado, mas não existe rota na rede.",
    "origem_inexistente": "País não cadastrado. “{codigo}” não está entre os países atendidos.",
    "destino_inexistente": "País não cadastrado. “{codigo}” não está entre os países atendidos.",
    "fora_da_rede": "País fora da rede. “{codigo}” não está no Grafo.",
    "rede_indisponivel": "Rede indisponível. A rota não pôde ser calculada.",
    "criterio_invalido": "Selecione um critério válido.",
}


def codigos_paises(tabela_paises):
    """Códigos cadastrados na Tabela Hash (os vértices do Grafo)."""
    return [codigo for codigo, _ in tabela_paises.listar()]


def _codigo(valor):
    return str(valor or "").strip().upper()


def _arestas_do_caminho(caminho):
    return [[a, b] for a, b in zip(caminho, caminho[1:])]


# =============================================================================
# PÁGINA REDE (admin): BFS, DFS e Dijkstra por menor latência
# =============================================================================

def executar_busca(grafo, tabela_paises, algoritmo, origem, destino=None):
    """
    Executa um algoritmo para a página Rede do admin.
    O Dijkstra é sempre por menor latência (D-08).

    Devolve {"sucesso", "mensagem", "algoritmo", "resultado", "imagem"}.
    """
    algoritmo = str(algoritmo or "").strip().lower()
    origem = _codigo(origem)
    destino = _codigo(destino)

    execucao = {"sucesso": False, "mensagem": "", "algoritmo": algoritmo,
                "resultado": None, "imagem": None}

    if algoritmo not in ALGORITMOS:
        execucao["mensagem"] = "Selecione um algoritmo válido (BFS, DFS ou Dijkstra)."
        return execucao

    if not grafo.disponivel:
        execucao["mensagem"] = grafo.erro or MENSAGENS["rede_indisponivel"]
        return execucao

    # Origem (e destino, no Dijkstra) precisam existir na Hash e no Grafo.
    a_conferir = [origem] + ([destino] if algoritmo == "dijkstra" else [])
    for codigo in a_conferir:
        if tabela_paises.buscar(codigo) is None:
            execucao["mensagem"] = MENSAGENS["origem_inexistente"].format(codigo=codigo)
            return execucao
        if not grafo.contem(codigo):
            execucao["mensagem"] = MENSAGENS["fora_da_rede"].format(codigo=codigo)
            return execucao

    try:
        if algoritmo == "bfs":
            resultado = grafo.bfs(origem)
        elif algoritmo == "dfs":
            resultado = grafo.dfs(origem)
        else:
            resultado = grafo.menor_caminho(origem, destino, "menor_latencia")
    except ValueError as erro:
        execucao["mensagem"] = str(erro)
        return execucao

    if resultado is None:   # Dijkstra sem caminho
        execucao["mensagem"] = (f"Sem caminho. Não existe rota entre {origem} "
                                f"e {destino} na rede.")
        return execucao

    if algoritmo == "dijkstra":
        imagem = desenhar(grafo, resultado["caminho"],
                          _arestas_do_caminho(resultado["caminho"]),
                          origem=origem, destino=destino, peso="latencia_ms")
    else:
        imagem = desenhar(grafo, resultado["ordem"], resultado["arestas_percorridas"],
                          origem=origem, peso="latencia_ms")

    execucao.update({"sucesso": True, "resultado": resultado, "imagem": imagem})
    return execucao


# =============================================================================
# ROTA: Consulta integrada (admin) e Minha conectividade (cliente)
# =============================================================================

def calcular_rota(grafo, tabela_paises, origem, destino, criterio):
    """
    Calcula a rota pelo critério escolhido (um Dijkstra por consulta).

    Devolve {"situacao", "mensagem", "rota", "imagem"}. A rota segue o
    formato 4.5.2 e ganha a chave "nomes" ({codigo: nome do país}).
    """
    origem = _codigo(origem)
    destino = _codigo(destino)
    criterio = str(criterio or "").strip()

    def encerrar(situacao, codigo=""):
        return {"situacao": situacao,
                "mensagem": MENSAGENS[situacao].format(codigo=codigo),
                "rota": None, "imagem": None}

    if criterio not in CRITERIOS:
        return encerrar("criterio_invalido")

    if not grafo.disponivel:
        return encerrar("rede_indisponivel")

    if tabela_paises.buscar(origem) is None:
        return encerrar("origem_inexistente", origem)
    if tabela_paises.buscar(destino) is None:
        return encerrar("destino_inexistente", destino)

    for codigo in (origem, destino):
        if not grafo.contem(codigo):
            return encerrar("fora_da_rede", codigo)

    try:
        rota = grafo.menor_caminho(origem, destino, criterio)
    except ValueError:
        return encerrar("fora_da_rede", destino)

    if rota is None:
        return encerrar("sem_caminho")

    rota["nomes"] = {codigo: tabela_paises.buscar(codigo)["nome"] for codigo in rota["caminho"]}

    situacao = "trivial" if origem == destino else "ok"
    imagem = desenhar(grafo, rota["caminho"], _arestas_do_caminho(rota["caminho"]),
                      origem=origem, destino=destino, peso=rota["peso"])

    return {"situacao": situacao, "mensagem": MENSAGENS[situacao],
            "rota": rota, "imagem": imagem}


# =============================================================================
# SINCRONIZAÇÃO Tabela Hash × Grafo (D-03)
# =============================================================================

def sincronizar_grafo(grafo, tabela_paises):
    """Remonta os vértices depois de cadastrar ou excluir país."""
    if grafo.erro is None:
        grafo.sincronizar(codigos_paises(tabela_paises))