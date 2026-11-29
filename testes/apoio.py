"""Funções compartilhadas pelos testes, com isolamento dos arquivos JSON reais."""

import hashlib
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parent.parent
PASTA_ARQUIVOS = RAIZ / "arquivos"
ARQUIVOS_REAIS = tuple(
    nome for nome in (
        "clientes.json",
        "controle_ids.json",
        "historico.json",
        "paises.json",
        "pacotes.json",
        "rede.json",
    )
    if (PASTA_ARQUIVOS / nome).exists()
)


def hashes_reais():
    """Devolve o SHA-256 dos JSON reais existentes no projeto."""
    return {
        nome: hashlib.sha256((PASTA_ARQUIVOS / nome).read_bytes()).hexdigest()
        for nome in ARQUIVOS_REAIS
    }


def copiar_para_temporario():
    """Copia os JSON mutáveis para uma pasta temporária nova.

    Mantém os três primeiros valores para compatibilidade com os testes das
    etapas anteriores. Os caminhos adicionais ficam disponíveis na pasta.
    """
    pasta = Path(tempfile.mkdtemp(prefix="dgb_teste_"))
    for nome in ARQUIVOS_REAIS:
        shutil.copyfile(PASTA_ARQUIVOS / nome, pasta / nome)
    return pasta, pasta / "clientes.json", pasta / "controle_ids.json"


def caminhos_temporarios(pasta):
    """Mapeia o nome de cada JSON copiado para seu caminho temporário."""
    pasta = Path(pasta)
    return {nome: pasta / nome for nome in ARQUIVOS_REAIS}


@contextmanager
def historico_temporario():
    """Redireciona a persistência do histórico durante um teste."""
    pasta, _, _ = copiar_para_temporario()
    caminho = pasta / "historico.json"
    try:
        with patch("arquivos.persistencia_historico.CAMINHO_HISTORICO", caminho):
            yield caminho
    finally:
        apagar(pasta)


def apagar(pasta):
    shutil.rmtree(pasta, ignore_errors=True)


def inicializar(backend, caminho_clientes=None, caminho_controle=None):
    """Inicializa o backend e informa se os dados ficaram disponíveis."""
    backend.inicializar(caminho_clientes, caminho_controle)
    return backend._erro_indisponivel is None