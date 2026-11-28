
"""
DGB SIM — Serviço de conectividade.

Coordena a consulta integrada do enunciado:

    Árvore B (cliente) -> Tabela Hash (destino) -> pacote do cliente
    -> decisão de cobertura (Etapa 2: consultar_cobertura_cliente)
    -> Grafo + Dijkstra (Etapa 3: consultar_conectividade)

A consulta da Etapa 2 NÃO depende da rota: funciona para qualquer
cliente e qualquer destino. Os algoritmos ficam na classe Grafo;
este módulo só coordena as estruturas.
"""

# Backend de clientes da Etapa 2: buscas pelas Árvores B (ID e e-mail).
from servicos.clientes import buscar_cliente_por_id, buscar_cliente_por_email

from servicos.planos import plano_vigente, cobertura_do_plano, planos_compativeis

from servicos.rede import calcular_rota



# =====================================================================
# ETAPA 2 — CLIENTE × DESTINO
# =====================================================================

def _dados_publicos(cliente):
    """Cópia do registro sem a senha, para enviar ao template."""
    return {campo: valor for campo, valor in cliente.items() if campo != "senha"}


def consultar_cobertura_cliente(identificador, destino, tabela_paises, pacotes):
    """
    Consulta integrada da Etapa 2.

    identificador: ID do cliente ou e-mail (com "@").
    destino: código do país.

    Devolve um dicionário com:
    - sucesso: a consulta chegou à decisão de cobertura;
    - coberto: o plano do cliente cobre o destino;
    - situacao: código curto do resultado (usado pelos templates);
    - mensagem, cliente, pacote, destino, planos_compativeis;
    - passos: o que cada estrutura respondeu, na ordem;
    - instrumentacao: dados da busca na Árvore B.
    """
    identificador = str(identificador or "").strip()
    destino = str(destino or "").strip().upper()

    resposta = {
        "sucesso": False,
        "coberto": False,
        "situacao": None,
        "mensagem": "",
        "cliente": None,
        "pacote": None,
        "destino": None,
        "planos_compativeis": [],
        "passos": [],
        "instrumentacao": None,
    }

    def encerrar(situacao, mensagem, sucesso=False):
        resposta["situacao"] = situacao
        resposta["mensagem"] = mensagem
        resposta["sucesso"] = sucesso
        return resposta

    if not identificador or not destino:
        return encerrar("dados_incompletos", "Informe o cliente (ID ou e-mail) e o destino.")

    # -----------------------------------------------------------------
    # 1. ÁRVORE B: localizar o cliente (por e-mail ou por ID)
    # -----------------------------------------------------------------
    if "@" in identificador:
        cliente, instrumentacao = buscar_cliente_por_email(identificador)
        estrutura = "Árvore B de e-mail"
    else:
        cliente, instrumentacao = buscar_cliente_por_id(identificador)
        estrutura = "Árvore B de ID"

    resposta["instrumentacao"] = instrumentacao
    resposta["passos"].append({
        "estrutura": estrutura,
        "operacao": f"buscar({instrumentacao['chave']!r})",
        "resultado": (f"posição {instrumentacao['posicao']} no arquivo"
                      if instrumentacao["encontrado"] else "chave não encontrada"),
        "simulado": instrumentacao["simulado"],
    })

    if cliente is None:
        return encerrar("nao_encontrado", "Cadastro não localizado.")

    resposta["cliente"] = _dados_publicos(cliente)

    # -----------------------------------------------------------------
    # 2. STATUS: cliente inativo encerra a consulta
    # -----------------------------------------------------------------
    if cliente["status"] != "ativo":
        return encerrar(
            "inativo",
            "Cliente inativo: a consulta de conectividade está bloqueada."
        )

    # -----------------------------------------------------------------
    # 3. TABELA HASH: consultar o destino pela chave
    # -----------------------------------------------------------------
    pais = tabela_paises.buscar(destino)

    resposta["passos"].append({
        "estrutura": "Tabela Hash",
        "operacao": f"buscar({destino!r})",
        "resultado": "país encontrado" if pais else "chave não encontrada",
        "simulado": False,
    })

    if pais is None:
        return encerrar(
            "destino_inexistente",
            f"O país {destino} não está cadastrado como atendido."
        )

    resposta["destino"] = {"codigo": destino, **pais}
    compativeis = planos_compativeis(pais, pacotes)

    # -----------------------------------------------------------------
    # 4. PACOTE do cliente no catálogo
    # -----------------------------------------------------------------
    if cliente["pacote"] is None:
        resposta["planos_compativeis"] = compativeis
        return encerrar("sem_plano", "O cliente não possui plano contratado.", sucesso=True)

    pacote = pacotes.get(str(cliente["pacote"]))

    resposta["passos"].append({
        "estrutura": "Catálogo de pacotes (JSON)",
        "operacao": f"pacote {cliente['pacote']}",
        "resultado": pacote["nome"] if pacote else "não existe no catálogo",
        "simulado": False,
    })

    if pacote is None:
        return encerrar(
            "pacote_inexistente",
            f"Inconsistência cadastral: o pacote {cliente['pacote']} não existe no catálogo."
        )

    resposta["pacote"] = {"codigo": str(cliente["pacote"]), **pacote}

    # -----------------------------------------------------------------
    # 5. VIGÊNCIA (plano expirado não desativa o cliente)
    # -----------------------------------------------------------------
    if not plano_vigente(cliente):
        resposta["planos_compativeis"] = compativeis
        return encerrar(
            "expirado",
            "O plano do cliente expirou. É necessária uma nova contratação.",
            sucesso=True
        )

    # -----------------------------------------------------------------
    # 6. DECISÃO DE COBERTURA
    # -----------------------------------------------------------------
    if cobertura_do_plano(pacote, cliente, destino, pais):
        resposta["coberto"] = True
        return encerrar(
            "coberto",
            f"Cobertura disponível em {pais['nome']} pelo plano {pacote['nome']}.",
            sucesso=True
        )

    resposta["planos_compativeis"] = compativeis

    if pacote.get("categoria") == "Basic":
        mensagem = (f"{pais['nome']} não está entre os 3 países escolhidos "
                    f"no plano {pacote['nome']}.")
    else:
        mensagem = f"O plano {pacote['nome']} não cobre {pais['nome']}."

    if not compativeis:
        mensagem += " Nenhum plano compatível com este destino."

    return encerrar("sem_cobertura", mensagem, sucesso=True)


# =====================================================================
# ETAPA 3 — CONSULTA INTEGRADA COMPLETA (Árvore B → Hash → pacote → Grafo)
# =====================================================================


# ATENÇÃO!!
# Bruno, esse dicionário e função foram criadas para as telas funcionarem antes
# da entrega da estrutura. Por favor, revise e corrija o que for preciso.
# Obs: lembre de excluir do código comentários que não são importantes

NOMES_CRITERIOS = {"menor_latencia": "latência", "menor_custo": "custo"}

def consultar_conectividade(identificador, origem, destino, criterio,
                            tabela_paises, pacotes, grafo):
    """
    Consulta do enunciado (p. 7) e do diferencial, na ordem da B-07:

    1. consultar_cobertura_cliente: Árvore B → status → Tabela Hash →
       pacote → vigência → cobertura (Etapa 2, sem alteração);
    2. só se o destino estiver autorizado pelo plano: calcular_rota
       (Grafo + Dijkstra), acrescentando o passo "Grafo" em passos.

    Devolve as chaves de consultar_cobertura_cliente mais:
    autorizado, rota_disponivel, situacao_rota, mensagem_rota, rota e imagem.
    """
    resposta = consultar_cobertura_cliente(identificador, destino, tabela_paises, pacotes)

    resposta.update({
        "autorizado": resposta["coberto"],   # quadro "Destino autorizado pelo plano" (B-06)
        "rota_disponivel": False,            # quadro "Rota disponível na rede" (B-06)
        "situacao_rota": None,
        "mensagem_rota": "",
        "rota": None,
        "imagem": None,
    })

    if not resposta["coberto"]:
        return resposta                      # sem autorização, a rota não é calculada

    origem = str(origem or "").strip().upper()
    destino = str(destino or "").strip().upper()

    calculo = calcular_rota(grafo, tabela_paises, origem, destino, criterio)
    rota = calculo["rota"]

    resposta.update({
        "rota_disponivel": rota is not None,
        "situacao_rota": calculo["situacao"],
        "mensagem_rota": calculo["mensagem"],
        "rota": rota,
        "imagem": calculo["imagem"],
    })

    peso = NOMES_CRITERIOS.get(criterio, criterio)
    resposta["passos"].append({
        "estrutura": "Grafo",
        "operacao": f"Dijkstra({origem}, {destino}, {peso})",
        "resultado": (f"rota encontrada · {rota['saltos']} saltos" if rota
                      else calculo["mensagem"]),
        "simulado": False,
    })

    return resposta
