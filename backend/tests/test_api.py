import httpx
import pytest

from passaquando import banco


def test_busca_ignora_metro_e_acha_pelo_destino(cliente):
    assert [v["id"] for v in cliente.get("/api/linhas", params={"busca": "bairro"}).json()] == ["100-10-0"]
    assert cliente.get("/api/linhas", params={"busca": "metr"}).json() == []
    assert cliente.get("/api/linhas", params={"busca": "%"}).json() == []


def test_paradas_proximas(cliente):
    perto = cliente.get("/api/paradas/proximas", params={"lat": -23.5401, "lon": -46.6}).json()
    assert perto[0]["nome"] == "Ponto 1"
    assert perto[0]["viagens"][0]["linha"] == "100-10"


def test_espera_mostra_que_o_real_passa_do_prometido(cliente):
    dados = cliente.get("/api/espera", params={"viagem": "100-10-0", "parada": "3"}).json()
    assert dados["prometido"] == 600
    medidas = [h["real"] for h in dados["por_hora"] if h["real"]]
    assert len(medidas) == 24 and sum(medidas) / 24 > 600


def test_sem_promessa_no_dia_em_que_a_linha_nao_roda(cliente, motor):
    def rodar(dias):
        with motor.begin() as con:
            con.execute(banco.viagens.update().values(dias=dias))
    rodar("0000000")
    try:
        dados = cliente.get("/api/espera", params={"viagem": "100-10-0", "parada": "3"}).json()
    finally:
        rodar("1111111")
    assert dados["prometido"] is None and not any(h["prometido"] for h in dados["por_hora"])


def test_espera_continua_no_ar_sem_a_sptrans(cliente, monkeypatch):
    from passaquando import api

    def falhar(*_):
        raise httpx.ConnectError("fora do ar")
    monkeypatch.setattr(api.fonte, "previsoes", falhar)
    dados = cliente.get("/api/espera", params={"viagem": "100-10-0", "parada": "3"}).json()
    assert dados["proximos"] is None and dados["por_hora"]


def test_quando_sair(cliente):
    base = {"viagem": "100-10-0", "parada": "2", "destino": "6", "ate": "08:00"}
    dados = cliente.get("/api/sair", params=base).json()
    # 4,4 km a cerca de 4 m/s levam uns 18 min; o resto é a margem da espera.
    assert 18 < dados["minutos"] < 90
    assert cliente.get("/api/sair", params={**base, "destino": "1"}).status_code == 422


def test_onibus_na_rua(cliente):
    onibus = cliente.get("/api/viagens/100-10-0/onibus").json()
    assert onibus and all(0 <= o["metros"] < 9000 for o in onibus)


@pytest.mark.parametrize("url", ["/api/viagens/nada", "/api/espera?viagem=100-10-0&parada=999"])
def test_desconhecido_da_404(cliente, url):
    assert cliente.get(url).status_code == 404
