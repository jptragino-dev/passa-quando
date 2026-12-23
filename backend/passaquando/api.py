import time
from collections import defaultdict
from datetime import datetime, timedelta
from datetime import time as Hora
from statistics import median
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from . import banco, config, metricas
from .geo import METROS_POR_GRAU, distancia
from .olhovivo import OlhoVivo
from .simulador import Simulador

DIAS = 28
JUNTOS = 400  # metros

motor = banco.conectar()
fonte = Simulador(motor) if config.DEMONSTRACAO else OlhoVivo()
app = FastAPI(title="Passa Quando?", description="Espera prometida e espera real dos ônibus de São Paulo.")
L, P, V = banco.linhas.c, banco.paradas.c, banco.viagens.c
VP, PS = banco.viagem_paradas.c, banco.passagens.c


def conexao():
    with motor.connect() as con:
        yield con


Con = Annotated[object, Depends(conexao)]


def resumo_viagem(r) -> dict:
    return {"id": r.id, "linha": r.linha_id, "destino": r.destino, "cor": r.cor,
            "acompanhada": r.linha_id in config.LINHAS}


VIAGEM = select(V.id, V.linha_id, V.destino, V.sentido, L.cor, L.nome).join(
    banco.linhas, L.id == V.linha_id)


def exigir_parada(con, viagem: str, parada: str) -> float:
    metros = con.scalar(select(func.min(VP.metros)).where(VP.viagem_id == viagem, VP.parada_id == parada))
    if metros is None:
        raise HTTPException(404, "Esse ponto não faz parte dessa linha.")
    return metros


def historico(con, viagem: str, parada: str, desde: int):
    return con.execute(select(PS.veiculo, PS.quando).where(
        PS.viagem_id == viagem, PS.parada_id == parada, PS.quando >= desde).order_by(PS.quando)).all()


def buracos(con, desde: int) -> metricas.Buracos:
    quando = banco.coletas.c.quando
    pares = select(func.lag(quando).over(order_by=quando).label("a"), quando.label("b")).where(
        quando >= desde).subquery()
    return [tuple(r) for r in con.execute(select(pares.c.a, pares.c.b).where(pares.c.b - pares.c.a > 300))]


@app.get("/api/estado")
def estado(con: Con):
    return {"demonstracao": config.DEMONSTRACAO,
            "ultima_coleta": con.scalar(select(func.max(banco.coletas.c.quando)))}


@app.get("/api/linhas")
def buscar_linhas(con: Con, busca: Annotated[str, Query(max_length=60)] = ""):
    consulta = VIAGEM.order_by(V.linha_id, V.sentido)
    if termo := busca.strip():
        consulta = consulta.where(
            V.linha_id.icontains(termo, autoescape=True) | L.nome.icontains(termo, autoescape=True)
            | V.destino.icontains(termo, autoescape=True))
    else:
        consulta = consulta.where(V.linha_id.in_(config.LINHAS))
    return [resumo_viagem(r) for r in con.execute(consulta.limit(40))]


@app.get("/api/paradas/proximas")
def paradas_proximas(
    con: Con, lat: Annotated[float, Query(ge=-90, le=90)], lon: Annotated[float, Query(ge=-180, le=180)]
):
    margem = 600 / METROS_POR_GRAU
    perto = sorted(
        ({"id": p.id, "nome": p.nome, "metros": round(distancia(lat, lon, p.lat, p.lon))}
         for p in con.execute(select(banco.paradas).where(
             P.lat.between(lat - margem, lat + margem), P.lon.between(lon - margem * 1.1, lon + margem * 1.1)))),
        key=lambda p: p["metros"])[:6]
    por_parada = defaultdict(list)
    for r in con.execute(VIAGEM.add_columns(VP.parada_id).join(banco.viagem_paradas, VP.viagem_id == V.id)
                         .where(VP.parada_id.in_([p["id"] for p in perto])).distinct().order_by(V.id)):
        por_parada[r.parada_id].append(resumo_viagem(r))
    return [{**p, "viagens": por_parada[p["id"]]} for p in perto if por_parada[p["id"]]]


@app.get("/api/viagens/{viagem}")
def ver_viagem(viagem: str, con: Con):
    r = con.execute(VIAGEM.where(V.id == viagem)).first()
    if not r:
        raise HTTPException(404, "Linha não encontrada.")
    volta = con.scalar(select(V.id).where(V.linha_id == r.linha_id, V.id != viagem))
    paradas = con.execute(select(P.id, P.nome, VP.metros).join(banco.viagem_paradas, VP.parada_id == P.id)
                          .where(VP.viagem_id == viagem).order_by(VP.ordem))
    return {**resumo_viagem(r), "volta": volta, "paradas": [dict(p._mapping) for p in paradas]}


@app.get("/api/viagens/{viagem}/onibus")
def onibus_na_rua(viagem: str, con: Con):
    pos = banco.posicoes.c
    agora = int(time.time())
    lista = [
        {"veiculo": r.veiculo, "metros": r.metros, "acessivel": r.acessivel, "sinal_ha": max(agora - r.quando, 0)}
        for r in con.execute(select(banco.posicoes).where(
            pos.viagem_id == viagem, pos.quando > agora - 600).order_by(pos.metros))
    ]
    for i, atual in enumerate(lista):
        vizinhos = lista[max(i - 1, 0):i] + lista[i + 1:i + 2]
        atual["junto"] = any(abs(atual["metros"] - v["metros"]) < JUNTOS for v in vizinhos)
    return lista


@app.get("/api/espera")
def espera(viagem: str, parada: str, con: Con):
    exigir_parada(con, viagem, parada)
    agora = datetime.now(config.FUSO)
    desde = int((agora - timedelta(days=DIAS)).timestamp())
    passagens = [r.quando for r in historico(con, viagem, parada, desde)]
    medidos = metricas.intervalos(passagens, buracos(con, desde))
    prometidos = dict(con.execute(select(banco.intervalos.c.hora, banco.intervalos.c.segundos).where(
        banco.intervalos.c.viagem_id == viagem)).all())
    if con.scalar(select(V.dias).where(V.id == viagem))[agora.weekday()] == "0":
        prometidos = {}  # a linha não roda neste dia da semana
    reais = metricas.por_hora(medidos, metricas.tipo_de_dia(agora.date()))

    recentes = [v for q, v in medidos if q > agora.timestamp() - 3 * 3600]
    if len(recentes) >= 2:
        real = {"segundos": round(median(recentes)), "base": "agora"}
    elif agora.hour in reais:
        real = {"segundos": reais[agora.hour]["real"], "base": "historico"}
    else:
        real = None
    try:
        proximos = fonte.previsoes(parada, viagem)[:4]
    except httpx.HTTPError:
        proximos = None
    return {
        "proximos": proximos,
        "prometido": prometidos.get(agora.hour),
        "real": real,
        "ultima_passagem": passagens[-1] if passagens else None,
        "tipo_de_dia": metricas.tipo_de_dia(agora.date()),
        "por_hora": [{"hora": h, "prometido": prometidos.get(h), **reais.get(
            h, {"real": None, "espera": None, "medicoes": 0})} for h in range(24)],
    }


@app.get("/api/sair")
def quando_sair(viagem: str, parada: str, destino: str, ate: Hora, con: Con):
    if exigir_parada(con, viagem, parada) >= exigir_parada(con, viagem, destino):
        raise HTTPException(422, "O destino precisa vir depois do ponto de embarque.")
    agora = datetime.now(config.FUSO)
    alvo = datetime.combine(agora.date(), ate.replace(tzinfo=None), config.FUSO)
    if alvo <= agora:
        alvo += timedelta(days=1)
    desde = int((agora - timedelta(days=DIAS + 1)).timestamp())
    lados = []
    for ponto in (parada, destino):
        por_veiculo = defaultdict(list)
        for r in historico(con, viagem, ponto, desde):
            por_veiculo[r.veiculo].append(r.quando)
        lados.append(por_veiculo)
    inicio = con.scalar(select(func.min(banco.coletas.c.quando))) or int(agora.timestamp())
    resultado = metricas.antecedencia(*lados, alvo, DIAS, buracos(con, desde), max(inicio, desde))
    if not resultado:
        return None
    saida = alvo - timedelta(seconds=resultado["segundos"])
    return {"estar_no_ponto": saida.strftime("%H:%M"), "minutos": round(resultado["segundos"] / 60),
            "dias": resultado["dias"], "tipo_de_dia": metricas.tipo_de_dia(alvo.date())}


SITE = config.RAIZ / "frontend" / "dist"
if SITE.exists():
    app.mount("/", StaticFiles(directory=SITE, html=True))
