import csv
import io
import os
import tempfile
import zipfile

import pytest

os.environ["SPTRANS_TOKEN"] = ""
os.environ["LINHAS"] = "100-10"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/teste.db")


def _gtfs() -> bytes:
    pontos = [(-23.55 + i * 0.001, -46.6) for i in range(80)]
    tabelas = {
        "routes.txt": [{"route_id": "100-10", "route_long_name": "Centro - Bairro", "route_type": 3, "route_color": "002F6C"},
                       {"route_id": "METRO", "route_long_name": "Metrô", "route_type": 1, "route_color": ""}],
        "calendar.txt": [{"service_id": "USD", "monday": 1, "tuesday": 1, "wednesday": 1, "thursday": 1, "friday": 1,
                              "saturday": 1, "sunday": 1}],
        "stops.txt": [{"stop_id": i, "stop_name": f"Ponto {i}", "stop_lat": pontos[i * 10][0], "stop_lon": -46.6}
                      for i in range(8)],
        "trips.txt": [{"route_id": "100-10", "service_id": "USD", "trip_id": "100-10-0", "trip_headsign": "Bairro",
                           "direction_id": 0, "shape_id": 1}],
        "shapes.txt": [{"shape_id": 1, "shape_pt_sequence": i + 1, "shape_pt_lat": a, "shape_pt_lon": b}
                       for i, (a, b) in enumerate(pontos)],
        "stop_times.txt": [{"trip_id": "100-10-0", "stop_sequence": i + 1, "stop_id": i} for i in range(8)],
        "frequencies.txt": [{"trip_id": "100-10-0", "start_time": f"{h:02}:00:00", "headway_secs": 600}
                            for h in range(24)],
    }
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as z:
        for nome, registros in tabelas.items():
            texto = io.StringIO()
            escritor = csv.DictWriter(texto, registros[0])
            escritor.writeheader()
            escritor.writerows(registros)
            z.writestr(nome, texto.getvalue())
    return saida.getvalue()


@pytest.fixture(scope="session")
def motor():
    from passaquando import banco, gtfs
    motor = banco.conectar(os.environ["DATABASE_URL"])
    gtfs.importar(motor, _gtfs())
    return motor


@pytest.fixture(scope="session")
def cliente(motor):
    from fastapi.testclient import TestClient

    from passaquando import api, coletor
    api.fonte.semear(motor)
    coletor.coletar(motor, api.fonte, coletor.criar_rastreador(motor))
    return TestClient(api.app)
