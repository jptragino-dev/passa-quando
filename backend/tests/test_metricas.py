from datetime import datetime, timedelta

from passaquando import metricas
from passaquando.config import FUSO

MIN = 60


def test_espera_media_pesa_os_intervalos_longos():
    assert metricas.espera_media([15 * MIN, 15 * MIN]) == 450
    assert metricas.espera_media([5 * MIN, 25 * MIN]) == 650  # 10,8 min, e não 7,5
    assert metricas.espera_media([]) is None


def test_intervalos_ignoram_madrugada_e_coletor_parado():
    passagens = [0, 600, 1200, 1200 + 4 * 3600]
    assert metricas.intervalos(passagens, []) == [(600, 600), (1200, 600)]
    assert metricas.intervalos(passagens, [(700, 1100)]) == [(600, 600)]


def test_por_hora_separa_tipo_de_dia_e_exige_tres_medicoes():
    terca = int(datetime(2026, 12, 15, 8, 30, tzinfo=FUSO).timestamp())
    domingo = int(datetime(2026, 12, 20, 8, 30, tzinfo=FUSO).timestamp())
    lista = [(terca, 600), (terca, 900), (terca, 1200), (domingo, 3600)]
    assert metricas.por_hora(lista, "util")[8]["real"] == 900
    assert metricas.por_hora(lista, "domingo") == {}


def _dias(folgas):
    """Um ônibus por dia útil: embarca `folga` minutos antes das 8h e leva 20 min."""
    alvo = datetime(2026, 12, 18, 8, 0, tzinfo=FUSO)
    embarques, chegadas, d = {}, {}, 0
    for i, folga in enumerate(folgas):
        d += 1
        while (alvo - timedelta(days=d)).weekday() > 4:
            d += 1
        fim = int((alvo - timedelta(days=d)).timestamp())
        embarques[str(i)] = [fim - folga * MIN]
        chegadas[str(i)] = [fim - folga * MIN + 20 * MIN]
    return embarques, chegadas, alvo


def test_antecedencia_cobre_90_por_cento_dos_dias():
    embarques, chegadas, alvo = _dias([25, 25, 25, 25, 25, 25, 25, 25, 40, 90])
    resultado = metricas.antecedencia(embarques, chegadas, alvo, 14, [], 0)
    assert resultado == {"segundos": 40 * MIN, "dias": 10}


def test_antecedencia_nao_chuta_com_pouco_historico():
    embarques, chegadas, alvo = _dias([25, 25, 25])
    assert metricas.antecedencia(embarques, chegadas, alvo, 3, [], 0) is None


def test_onibus_que_chega_atrasado_nao_conta():
    embarques, chegadas, alvo = _dias([10] * 6)  # embarca 7h50 e chega 8h10
    assert metricas.antecedencia(embarques, chegadas, alvo, 8, [], 0) is None
