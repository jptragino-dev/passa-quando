"""Processo contínuo: a cada minuto lê os ônibus e grava por onde passaram."""
import json
import logging
import time

import httpx
from sqlalchemy import delete, func, insert, select

from . import banco, config
from .olhovivo import OlhoVivo
from .rastreador import Rastreador
from .simulador import Simulador

log = logging.getLogger("coletor")


def criar_rastreador(motor) -> Rastreador:
    v, vp = banco.viagens.c, banco.viagem_paradas.c
    with motor.connect() as con:
        trajetos = {r.id: json.loads(r.trajeto) for r in con.execute(
            select(v.id, v.trajeto).where(v.linha_id.in_(config.LINHAS)))}
        paradas = {viagem: [] for viagem in trajetos}
        for r in con.execute(select(vp.viagem_id, vp.parada_id, vp.metros)
                             .where(vp.viagem_id.in_(trajetos)).order_by(vp.ordem)):
            paradas[r.viagem_id].append((r.parada_id, r.metros))
    return Rastreador(trajetos, paradas)


def coletar(motor, fonte, rastreador: Rastreador) -> int:
    agora = int(time.time())
    # Dicionário porque a SPTrans pode repetir o mesmo veículo na mesma resposta.
    lidas = {p.veiculo: p for p in fonte.posicoes() if p.viagem_id in rastreador.trajetos}
    novas = {passagem for p in lidas.values() for passagem in rastreador.mover(p)}
    with motor.begin() as con:
        banco.gravar_novos(con, banco.passagens, [vars(p) for p in novas])
        con.execute(delete(banco.posicoes))
        atuais = [
            {"veiculo": p.veiculo, "viagem_id": p.viagem_id, "quando": p.quando, "acessivel": p.acessivel,
             "metros": rastreador.estado[p.veiculo][1]}
            for p in lidas.values() if p.veiculo in rastreador.estado
        ]
        if atuais:
            con.execute(insert(banco.posicoes), atuais)
        banco.gravar_novos(con, banco.coletas, [{"quando": agora}])
        limite = agora - config.DIAS_GUARDADOS * 86400
        con.execute(delete(banco.passagens).where(banco.passagens.c.quando < limite))
        con.execute(delete(banco.coletas).where(banco.coletas.c.quando < limite))
    return len(novas)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # o log dele mostraria o token na URL
    motor = banco.conectar()
    with motor.connect() as con:
        if not con.scalar(select(func.count()).select_from(banco.linhas)):
            raise SystemExit("Banco vazio. Rode antes: python -m passaquando.gtfs")
    if config.DEMONSTRACAO:
        log.info("Sem SPTRANS_TOKEN: usando ônibus simulados")
        fonte = Simulador(motor)
        with motor.connect() as con:
            ultima = con.scalar(select(func.max(banco.coletas.c.quando))) or 0
        if time.time() - ultima > 600:
            fonte.semear(motor)
    else:
        fonte = OlhoVivo()
    rastreador = criar_rastreador(motor)
    while True:
        inicio = time.monotonic()
        try:
            log.info("%d passagens novas", coletar(motor, fonte, rastreador))
        except httpx.HTTPError as erro:
            log.warning("SPTrans indisponível, tento de novo em 1 minuto: %s", erro)
        time.sleep(max(config.INTERVALO_COLETA - (time.monotonic() - inicio), 1))


if __name__ == "__main__":
    main()
