"""Importa a tabela oficial de horários da SPTrans (GTFS)."""
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict

import httpx
from sqlalchemy import insert

from . import banco, geo

URL = "https://www.sptrans.com.br/umbraco/Surface/PerfilDesenvolvedor/BaixarGTFS"
DIAS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def importar(motor, conteudo: bytes) -> dict[str, int]:
    arquivo = zipfile.ZipFile(io.BytesIO(conteudo))

    def ler(nome):
        return csv.DictReader(io.TextIOWrapper(arquivo.open(nome), "utf-8-sig"))

    linhas = [
        {"id": r["route_id"], "nome": r["route_long_name"], "cor": f"#{r['route_color'] or '555555'}"}
        for r in ler("routes.txt") if r["route_type"] == "3"
    ]
    ids = {linha["id"] for linha in linhas}
    dias = {r["service_id"]: "".join(r[d] for d in DIAS) for r in ler("calendar.txt")}
    paradas = {
        r["stop_id"]: {"id": r["stop_id"], "nome": r["stop_name"],
                       "lat": float(r["stop_lat"]), "lon": float(r["stop_lon"])}
        for r in ler("stops.txt")
    }
    brutas = [r for r in ler("trips.txt") if r["route_id"] in ids]
    usados = {r["shape_id"] for r in brutas}
    tracados = defaultdict(list)
    for r in ler("shapes.txt"):
        if r["shape_id"] in usados:
            tracados[r["shape_id"]].append(
                (int(r["shape_pt_sequence"]), float(r["shape_pt_lat"]), float(r["shape_pt_lon"])))
    trajetos = {k: geo.medir([p[1:] for p in sorted(v)]) for k, v in tracados.items()}

    sequencias = defaultdict(list)
    for r in ler("stop_times.txt"):
        sequencias[r["trip_id"]].append((int(r["stop_sequence"]), r["stop_id"]))

    viagens, viagem_paradas = [], []
    for r in brutas:
        trajeto = trajetos.get(r["shape_id"])
        if not trajeto or r["trip_id"] not in sequencias:
            continue
        viagens.append({
            "id": r["trip_id"], "linha_id": r["route_id"], "sentido": int(r["direction_id"]),
            "destino": r["trip_headsign"], "dias": dias[r["service_id"]],
            "trajeto": json.dumps([[round(a, 6), round(b, 6), round(m, 1)] for a, b, m in trajeto]),
        })
        metros = 0.0
        for ordem, parada_id in sorted(sequencias[r["trip_id"]]):
            p = paradas[parada_id]
            achado = geo.projetar(trajeto, p["lat"], p["lon"], a_partir=metros)
            if achado is None or achado < metros:
                continue  # parada fora do traçado: sem posição confiável, não dá para medir
            metros = achado
            viagem_paradas.append({"viagem_id": r["trip_id"], "ordem": ordem,
                                   "parada_id": parada_id, "metros": metros})

    validas = {v["id"] for v in viagens}
    intervalos = {}
    for r in ler("frequencies.txt"):
        if r["trip_id"] in validas:
            chave = (r["trip_id"], int(r["start_time"][:2]) % 24)
            intervalos[chave] = {"viagem_id": chave[0], "hora": chave[1],
                                 "segundos": int(r["headway_secs"])}

    tabelas = [
        (banco.linhas, linhas), (banco.paradas, list(paradas.values())), (banco.viagens, viagens),
        (banco.viagem_paradas, viagem_paradas), (banco.intervalos, list(intervalos.values())),
    ]
    with motor.begin() as con:
        for tabela, _ in reversed(tabelas):
            con.execute(tabela.delete())
        for tabela, registros in tabelas:
            if registros:
                con.execute(insert(tabela), registros)
    return {tabela.name: len(registros) for tabela, registros in tabelas}


def main() -> None:
    if len(sys.argv) > 1:
        with open(sys.argv[1], "rb") as f:
            conteudo = f.read()
    else:
        resposta = httpx.get(URL, timeout=120, follow_redirects=True)
        resposta.raise_for_status()
        conteudo = resposta.content
    print(importar(banco.conectar(), conteudo))


if __name__ == "__main__":
    main()
