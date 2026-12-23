"""Transforma posições de GPS em passagens: "o ônibus X passou no ponto Y às Z"."""
from dataclasses import dataclass

from . import geo

SEM_SINAL_MAXIMO = 300  # depois disso não dá para saber quando o ônibus passou em cada ponto
VELOCIDADE_MAXIMA = 28  # m/s, cerca de 100 km/h: acima disso é erro de GPS


@dataclass(frozen=True)
class Posicao:
    veiculo: str
    viagem_id: str
    lat: float
    lon: float
    quando: int
    acessivel: bool


@dataclass(frozen=True)
class Passagem:
    viagem_id: str
    parada_id: str
    veiculo: str
    quando: int


class Rastreador:
    def __init__(self, trajetos: dict[str, geo.Trajeto], paradas: dict[str, list[tuple[str, float]]]):
        self.trajetos = trajetos
        self.paradas = paradas
        self.estado: dict[str, tuple[str, float, int]] = {}

    def mover(self, p: Posicao) -> list[Passagem]:
        trajeto = self.trajetos.get(p.viagem_id)
        if not trajeto:
            return []
        viagem, antes, quando = self.estado.get(p.veiculo, ("", 0.0, 0))
        intervalo = p.quando - quando
        if viagem == p.viagem_id and intervalo <= 0:
            return []
        if viagem != p.viagem_id or intervalo > SEM_SINAL_MAXIMO:
            return self._recomecar(p, trajeto)

        agora = geo.projetar(trajeto, p.lat, p.lon, a_partir=max(antes - 200, 0))
        if agora is None:
            return []  # desvio de rota: espera voltar ao traçado ou o sinal vencer
        if agora - antes > VELOCIDADE_MAXIMA * intervalo:
            return self._recomecar(p, trajeto)
        self.estado[p.veiculo] = (viagem, max(agora, antes), p.quando)
        return [
            Passagem(viagem, parada, p.veiculo,
                     round(quando + intervalo * (metros - antes) / (agora - antes)))
            for parada, metros in self.paradas[viagem] if antes < metros <= agora
        ]

    def _recomecar(self, p: Posicao, trajeto: geo.Trajeto) -> list[Passagem]:
        metros = geo.projetar(trajeto, p.lat, p.lon)
        if metros is None:
            self.estado.pop(p.veiculo, None)
        else:
            self.estado[p.veiculo] = (p.viagem_id, metros, p.quando)
        return []
