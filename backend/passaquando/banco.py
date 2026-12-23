from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
)
from sqlalchemy.dialects import postgresql, sqlite

from . import config

meta = MetaData()

linhas = Table(
    "linhas", meta,
    Column("id", String, primary_key=True),
    Column("nome", String, nullable=False),
    Column("cor", String, nullable=False),
)
paradas = Table(
    "paradas", meta,
    Column("id", String, primary_key=True),
    Column("nome", String, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
)
viagens = Table(
    "viagens", meta,
    Column("id", String, primary_key=True),
    Column("linha_id", ForeignKey("linhas.id"), nullable=False, index=True),
    Column("sentido", Integer, nullable=False),
    Column("destino", String, nullable=False),
    Column("dias", String(7), nullable=False),  # "1111100" = segunda a sexta
    Column("trajeto", Text, nullable=False),  # JSON [[lat, lon, metros], ...]
)
viagem_paradas = Table(
    "viagem_paradas", meta,
    Column("viagem_id", ForeignKey("viagens.id"), primary_key=True),
    Column("ordem", Integer, primary_key=True),
    Column("parada_id", ForeignKey("paradas.id"), nullable=False, index=True),
    Column("metros", Float, nullable=False),
)
intervalos = Table(
    "intervalos", meta,
    Column("viagem_id", ForeignKey("viagens.id"), primary_key=True),
    Column("hora", Integer, primary_key=True),
    Column("segundos", Integer, nullable=False),
)
# Horários em segundos desde 1970 (UTC). A conversão para São Paulo acontece só na leitura.
# Sem chave estrangeira: a tabela oficial é recarregada e o histórico precisa sobreviver a isso.
passagens = Table(
    "passagens", meta,
    Column("viagem_id", String, primary_key=True),
    Column("parada_id", String, primary_key=True),
    Column("quando", BigInteger, primary_key=True),  # antes do veículo: a chave atende às consultas
    Column("veiculo", String, primary_key=True),
)
posicoes = Table(
    "posicoes", meta,
    Column("veiculo", String, primary_key=True),
    Column("viagem_id", String, nullable=False, index=True),
    Column("metros", Float, nullable=False),
    Column("quando", BigInteger, nullable=False),
    Column("acessivel", Boolean, nullable=False),
)
coletas = Table("coletas", meta, Column("quando", BigInteger, primary_key=True))


def conectar(url: str = config.BANCO):
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    motor = create_engine(url)
    if motor.dialect.name == "sqlite":
        @event.listens_for(motor, "connect")
        def _wal(conexao, _):
            conexao.execute("PRAGMA journal_mode=WAL")
            conexao.execute("PRAGMA busy_timeout=10000")
    meta.create_all(motor)
    return motor


def gravar_novos(con, tabela: Table, registros: list[dict]) -> None:
    """Insere e ignora o que já existe: reiniciar o coletor pode reler a mesma passagem."""
    dialeto = postgresql if con.dialect.name == "postgresql" else sqlite
    if registros:
        con.execute(dialeto.insert(tabela).on_conflict_do_nothing(), registros)
