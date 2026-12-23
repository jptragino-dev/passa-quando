from bisect import bisect_left
from math import cos, hypot, radians

METROS_POR_GRAU = 111_320
Trajeto = list[list[float]]  # [[lat, lon, metros desde o início], ...]


def distancia(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância plana em metros; dentro de uma cidade o erro é desprezível."""
    x = (lon2 - lon1) * cos(radians((lat1 + lat2) / 2))
    return hypot(x, lat2 - lat1) * METROS_POR_GRAU


def medir(pontos: list[tuple[float, float]], minimo: float = 15) -> Trajeto:
    """Acumula a distância ao longo do traçado e descarta pontos colados."""
    trajeto = [[*pontos[0], 0.0]]
    for i, (lat, lon) in enumerate(pontos[1:], 1):
        passo = distancia(*trajeto[-1][:2], lat, lon)
        if passo >= minimo or (i == len(pontos) - 1 and passo > 0):
            trajeto.append([lat, lon, trajeto[-1][2] + passo])
    return trajeto


def projetar(
    trajeto: Trajeto, lat: float, lon: float, a_partir: float = 0, raio: float = 100
) -> float | None:
    """Metros percorridos no traçado, ou None se o ponto está longe dele.

    Muitas linhas passam duas vezes pela mesma rua. Por isso, entre os trechos próximos,
    vale o primeiro grupo depois de `a_partir`, e não simplesmente o mais perto.
    """
    escala = cos(radians(lat))
    inicio = max(bisect_left(trajeto, a_partir, key=lambda p: p[2]) - 1, 0)
    melhor, onde = raio, None
    for (la1, lo1, m1), (la2, lo2, m2) in zip(trajeto[inicio:], trajeto[inicio + 1:]):
        if onde is not None and m1 - onde > 500:
            break
        dx, dy = (lo2 - lo1) * escala, la2 - la1
        px, py = (lon - lo1) * escala, lat - la1
        t = min(max((px * dx + py * dy) / (dx * dx + dy * dy or 1), 0), 1)
        d = hypot(px - t * dx, py - t * dy) * METROS_POR_GRAU
        if d < melhor:
            melhor, onde = d, m1 + t * (m2 - m1)
    return onde
