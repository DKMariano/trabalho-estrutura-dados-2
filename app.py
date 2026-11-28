from flask import Flask, redirect, url_for, flash

# Carrega os países do arquivo JSON na TabelaHash.
from arquivos.persistencia_paises import carregar_paises

# Erro dos índices de clientes (Árvores B), tratado para todas as rotas.
from servicos.clientes import ErroIndices

# ATENÇÃO!!!
# Bruno, hoje o Grafo e o carregar_rede vêm do substituto
# temporário em dados_site/dados_etapa03.py (mesma interface das seções 4.4 e 4.5).
# Por favor, lembre de trocar pelas linhas abaixo quando 
# Guilherme entregar a estrutura:
#   from estruturas.grafo import Grafo
#   from arquivos.persistencia_rede import carregar_rede
# Obs: lembre de excluir do código comentários que não são importantes
from dados_site.dados_etapa03 import GrafoDemonstrativo as Grafo, carregar_rede
from servicos.rede import codigos_paises

app = Flask(__name__)
app.secret_key = "dgb-sim-chave-de-desenvolvimento"

# Carrega os registros persistidos na estrutura em memória.
tabela_paises = carregar_paises()

# Grafo da rede internacional (Etapa 3): vértices vêm da Tabela Hash e as
# conexões do rede.json. Erro na rede não derruba as Etapas 1 e 2 (D-04).
# ATENÇÃO!!!!
# Bruno, esse trecho foi acrescentado por mim
# Por favor, revise. 
# Obs: lembre de excluir do código comentários que não são importantes
grafo_rede = Grafo()
try:
    grafo_rede.carregar(carregar_rede()["conexoes"], codigos_paises(tabela_paises))
except (OSError, ValueError) as erro:
    grafo_rede.erro = f"Rede indisponível: {erro}"


@app.template_filter("data_br")
def data_br(valor):
    """Mostra uma data ISO (2026-11-27T14:00:00-03:00) como 27/11/2026."""
    if not valor:
        return "—"
    return f"{valor[8:10]}/{valor[5:7]}/{valor[0:4]}"

def paginar(itens, pagina, por_pagina):
    """
    Divide a lista em páginas e devolve a página pedida com os números
    usados nas telas. Página fora do intervalo é ajustada para a mais próxima.
    """
    total = len(itens)
    total_paginas = max(1, (total + por_pagina - 1) // por_pagina)
    pagina = max(1, min(pagina, total_paginas))

    inicio = (pagina - 1) * por_pagina
    fim = inicio + por_pagina

    return {
        "itens": itens[inicio:fim],
        "total": total,
        "pagina": pagina,
        "total_paginas": total_paginas,
        "inicio": inicio + 1 if total else 0,
        "fim": min(fim, total),
    }


@app.errorhandler(ErroIndices)
def tratar_erro_indices(erro):
    flash(str(erro), "danger")
    return redirect(url_for("admin"))


# As rotas usam @app.route; por isso são importadas só aqui no fim,
# depois que app, tabela_paises, grafo_rede e paginar já existem.
# (importação circular entre o app.py e as rotas).
from rotas import publicas, cliente, admin  # noqa: E402,F401