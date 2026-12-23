"""Ônibus simulados sobre as linhas e os horários oficiais, para rodar sem token.

O sorteio usa a linha e o dia como semente: o mesmo dia sempre gera os mesmos ônibus.
"""
import json
import random
import time
from bisect import bisect_right
from datetime import date, datetime, timedelta
from functools import lru_cache

from sqlalchemy import insert, select

from . import banco, config
from .rastreador import Posicao

DIAS_DE_HISTORICO = 28


class Simulador:
    def __init__(self, motor):
        with motor.connect() as con:
            self.viagens = {
                v.id: v for v in con.execute(
                    select(banco.viagens).where(banco.viagens.c.linha_id.in_(config.LINHAS)))
            }
            self.trajetos = {k: json.loads(v.trajeto) for k, v in self.viagens.items()}
            self.paradas = {k: [] for k in self.viagens}
            for p in con.execute(select(banco.viagem_paradas).where(
                    banco.viagem_paradas.c.viagem_id.in_(self.viagens))
                    .order_by(banco.viagem_paradas.c.ordem)):
                self.paradas[p.viagem_id].append((p.parada_id, p.metros))
            self.intervalos = {}
            for i in con.execute(select(banco.intervalos).where(
                    banco.intervalos.c.viagem_id.in_(self.viagens))):
                self.intervalos[i.viagem_id, i.hora] = i.segundos
        self.corridas = lru_cache(maxsize=512)(self._corridas)

    def _corridas(self, viagem_id: str, dia: date) -> list[tuple[str, int, float]]:
        """(veículo, partida, velocidade em m/s) de cada viagem do dia."""
        if self.viagens[viagem_id].dias[dia.weekday()] == "0":
            return []
        sorte = random.Random(f"{viagem_id}{dia}")
        meia_noite = datetime.combine(dia, datetime.min.time(), config.FUSO).timestamp()
        corridas, segundo = [], 0.0
        while segundo < 86400:
            hora = int(segundo // 3600)
            intervalo = self.intervalos.get((viagem_id, hora))
            if not intervalo:
                segundo = (hora + 1) * 3600
                continue
            pico = hora in (6, 7, 8, 17, 18, 19)
            if sorte.random() > (0.36 if pico else 0.2):  # parte das viagens não sai
                partida = meia_noite + segundo + sorte.gauss(0, intervalo * 0.2)
                velocidade = max(sorte.gauss(4.1 if pico else 5.2, 0.45), 2.8)
                corridas.append((str(sorte.randint(10000, 29999)), int(partida), velocidade))
            segundo += intervalo
        return corridas

    @staticmethod
    def _sinal_ha(veiculo: str) -> int:
        """Um em cada nove ônibus fica com o GPS parado há alguns minutos."""
        return 240 if int(veiculo) % 9 == 0 else int(veiculo) % 40

    def _na_rua(self, agora: float):
        hoje = datetime.fromtimestamp(agora, config.FUSO).date()
        for viagem_id, trajeto in self.trajetos.items():
            for dia in (hoje - timedelta(days=1), hoje):
                for veiculo, partida, velocidade in self.corridas(viagem_id, dia):
                    atraso = self._sinal_ha(veiculo)
                    metros = (agora - atraso - partida) * velocidade
                    if 0 <= metros < trajeto[-1][2]:
                        yield viagem_id, veiculo, partida, velocidade, metros, int(agora - atraso)

    def posicoes(self) -> list[Posicao]:
        resultado = []
        for viagem_id, veiculo, _, _, metros, quando in self._na_rua(time.time()):
            trajeto = self.trajetos[viagem_id]
            i = min(bisect_right(trajeto, metros, key=lambda p: p[2]), len(trajeto) - 1)
            (la1, lo1, m1), (la2, lo2, m2) = trajeto[i - 1], trajeto[i]
            t = (metros - m1) / (m2 - m1)
            resultado.append(Posicao(veiculo, viagem_id, la1 + t * (la2 - la1), lo1 + t * (lo2 - lo1),
                                     quando, int(veiculo) % 5 != 0))
        return resultado

    def previsoes(self, parada_id: str, viagem_id: str) -> list[dict]:
        if viagem_id not in self.viagens:
            return []
        agora = time.time()
        alvo = next(m for p, m in self.paradas[viagem_id] if p == parada_id)
        return sorted((
            {"veiculo": veiculo, "acessivel": int(veiculo) % 5 != 0,
             "minutos": int((partida + alvo / velocidade - agora) // 60), "sinal_ha": int(agora - quando)}
            for v, veiculo, partida, velocidade, _, quando in self._na_rua(agora)
            if v == viagem_id and partida + alvo / velocidade > agora
        ), key=lambda p: p["minutos"])

    def semear(self, motor) -> None:
        """Cria o histórico de uma vez, como se o coletor rodasse há semanas."""
        agora = int(time.time())
        hoje = datetime.fromtimestamp(agora, config.FUSO).date()
        passagens = sorted({
            (viagem_id, parada, int(partida + metros / velocidade), veiculo)
            for viagem_id in self.viagens
            for d in range(DIAS_DE_HISTORICO + 1)
            for veiculo, partida, velocidade in self.corridas(viagem_id, hoje - timedelta(days=d))
            for parada, metros in self.paradas[viagem_id]
            if metros > 0 and partida + metros / velocidade < agora - self._sinal_ha(veiculo)
        })
        colunas = ("viagem_id", "parada_id", "quando", "veiculo")
        with motor.begin() as con:
            for tabela in (banco.passagens, banco.coletas, banco.posicoes):
                con.execute(tabela.delete())
            con.execute(insert(banco.passagens), [dict(zip(colunas, p)) for p in passagens])
            inicio = agora - DIAS_DE_HISTORICO * 86400
            con.execute(insert(banco.coletas), [{"quando": q} for q in range(inicio, agora, 60)])
