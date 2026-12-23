"""Contas sobre as passagens. Tudo em segundos desde 1970, sem acesso ao banco."""
import itertools
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, timedelta
from math import ceil
from statistics import median

from .config import FUSO

INTERVALO_MAXIMO = 3 * 3600  # acima disso é a pausa da madrugada, não espera
CONFIANCA = 0.9
DIAS_MINIMOS = 4  # quatro semanas de histórico têm quatro sábados

Buracos = list[tuple[int, int]]  # períodos em que o coletor ficou parado


def tipo_de_dia(dia: date) -> str:
    return {5: "sabado", 6: "domingo"}.get(dia.weekday(), "util")


def local(quando: int) -> datetime:
    return datetime.fromtimestamp(quando, FUSO)


def intervalos(passagens: list[int], buracos: Buracos) -> list[tuple[int, int]]:
    """(hora da passagem, segundos desde a anterior), sem os trechos em que faltou coleta."""
    return [
        (b, b - a) for a, b in itertools.pairwise(passagens)
        if b - a <= INTERVALO_MAXIMO and not any(i < b and f > a for i, f in buracos)
    ]


def espera_media(valores: list[int]) -> int | None:
    """Espera de quem chega ao ponto sem olhar o horário.

    Não é metade do intervalo médio: chega mais gente durante os intervalos longos.
    Com ônibus a cada 5 e 25 min, a média é 15, mas a espera típica é 10,8 e não 7,5.
    """
    total = sum(valores)
    return round(sum(v * v for v in valores) / (2 * total)) if total else None


def por_hora(lista: list[tuple[int, int]], tipo: str) -> dict[int, dict]:
    grupos = defaultdict(list)
    for quando, valor in lista:
        momento = local(quando)
        if tipo_de_dia(momento.date()) == tipo:
            grupos[momento.hour].append(valor)
    return {
        hora: {"real": round(median(v)), "espera": espera_media(v), "medicoes": len(v)}
        for hora, v in grupos.items() if len(v) >= 3
    }


def antecedencia(
    embarques: dict[str, list[int]], chegadas: dict[str, list[int]],
    alvo: datetime, dias: int, buracos: Buracos, coleta_desde: int,
) -> dict | None:
    """Com quanta antecedência estar no ponto para chegar ao destino até `alvo`.

    Em cada dia parecido do histórico, acha o último ônibus que chegou a tempo e vê quando ele
    passou no embarque. O resultado cobre 90% desses dias.
    """
    pares = []
    for veiculo, saidas in embarques.items():
        for chegada in chegadas.get(veiculo, []):
            i = bisect_right(saidas, chegada) - 1
            if i >= 0 and chegada - saidas[i] <= INTERVALO_MAXIMO:
                pares.append((chegada, saidas[i]))

    folgas = []
    for d in range(1, dias + 1):
        momento = alvo - timedelta(days=d)
        fim = int(momento.timestamp())
        inicio = fim - INTERVALO_MAXIMO
        if tipo_de_dia(momento.date()) != tipo_de_dia(alvo.date()) or inicio < coleta_desde:
            continue
        if any(i < fim and f > inicio for i, f in buracos):
            continue
        saidas = [s for c, s in pares if inicio <= s and c <= fim]
        folgas.append(fim - max(saidas) if saidas else INTERVALO_MAXIMO)
    if len(folgas) < DIAS_MINIMOS:
        return None
    folgas.sort()
    segundos = folgas[ceil(CONFIANCA * len(folgas)) - 1]
    return None if segundos >= INTERVALO_MAXIMO else {"segundos": segundos, "dias": len(folgas)}
