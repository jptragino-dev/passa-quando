from passaquando import geo
from passaquando.rastreador import Posicao, Rastreador

LAT = -23.55
GRAU = 1 / geo.METROS_POR_GRAU


def norte(metros):
    return LAT + metros * GRAU


RETA = geo.medir([(norte(m), -46.6) for m in range(0, 3001, 100)])


def novo(trajeto=RETA, paradas=(("a", 500), ("b", 1000))):
    return Rastreador({"L-0": trajeto}, {"L-0": list(paradas)})


def pos(metros, quando, lon=-46.6):
    return Posicao("123", "L-0", norte(metros), lon, quando, True)


def test_interpola_a_hora_em_cada_parada():
    r = novo()
    assert r.mover(pos(400, 1000)) == []
    assert [(p.parada_id, p.quando) for p in r.mover(pos(1200, 1080))] == [("a", 1010), ("b", 1060)]


def test_recuo_do_gps_nao_repete_passagem():
    r = novo()
    r.mover(pos(400, 1000))
    assert len(r.mover(pos(550, 1060))) == 1
    assert r.mover(pos(480, 1120)) == []
    assert r.mover(pos(600, 1180)) == []


def test_sem_sinal_por_muito_tempo_nao_inventa_passagem():
    r = novo()
    r.mover(pos(400, 1000))
    assert r.mover(pos(1200, 1400)) == []


def test_salto_impossivel_e_desvio_sao_descartados():
    r = novo()
    r.mover(pos(0, 1000))
    assert r.mover(pos(2900, 1010)) == []
    r = novo()
    r.mover(pos(400, 1000))
    assert r.mover(pos(700, 1060, lon=-46.59)) == []


def test_rua_de_ida_e_volta_usa_o_trecho_certo():
    ida = [(norte(m), -46.6) for m in range(0, 2001, 100)]
    trajeto = geo.medir(ida + ida[-2::-1])
    assert round(geo.projetar(trajeto, norte(500), -46.6)) == 500
    assert round(geo.projetar(trajeto, norte(500), -46.6, a_partir=2000)) == 3500
