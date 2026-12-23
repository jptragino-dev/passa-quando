import time

from sqlalchemy import func, select

from passaquando import banco, coletor
from passaquando.rastreador import Posicao


class Fonte:
    def __init__(self):
        self.agora = int(time.time())
        self.latitudes = iter([-23.549, -23.539] * 2)
        self.minuto = iter([60, 0] * 2)

    def posicoes(self):
        return [Posicao("777", "100-10-0", next(self.latitudes), -46.6, self.agora - next(self.minuto), True)]


def test_reler_a_mesma_passagem_nao_derruba_nem_duplica(motor):
    fonte = Fonte()
    for _ in range(2):  # o segundo ciclo simula o coletor reiniciado
        rastreador = coletor.criar_rastreador(motor)
        coletor.coletar(motor, fonte, rastreador)
        assert coletor.coletar(motor, fonte, rastreador) == 1
    with motor.connect() as con:
        assert con.scalar(select(func.count()).where(banco.passagens.c.veiculo == "777")) == 1
