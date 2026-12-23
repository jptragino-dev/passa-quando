import os
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[2]


def _carregar_env(caminho: Path) -> None:
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        chave, igual, valor = linha.partition("=")
        if igual and not chave.strip().startswith("#"):
            os.environ.setdefault(chave.strip(), valor.strip())


_carregar_env(RAIZ / ".env")

FUSO = ZoneInfo("America/Sao_Paulo")
TOKEN = os.getenv("SPTRANS_TOKEN", "")
# Sem token não há GPS: o site roda com ônibus simulados e avisa isso na tela.
DEMONSTRACAO = not TOKEN
# Arquivos separados para medições simuladas nunca se misturarem com as reais.
BANCO = os.getenv("DATABASE_URL", f"sqlite:///{(RAIZ / ('demo.db' if DEMONSTRACAO else 'dados.db')).as_posix()}")
# Guardar a cidade toda daria milhões de passagens por dia; o histórico cobre estas linhas.
LINHAS = [
    linha.strip()
    for linha in os.getenv(
        "LINHAS", "178L-10,971D-10,4491-10,8030-10,875A-10,715M-10"
    ).split(",")
    if linha.strip()
]
INTERVALO_COLETA = 60
DIAS_GUARDADOS = 60
