"""Exporta as linhas acompanhadas para a demonstração que roda só no navegador (GitHub Pages)."""
import json

from sqlalchemy import select

from . import banco, config


def exportar(motor) -> list[dict]:
    v, p, vp, i = banco.viagens.c, banco.paradas.c, banco.viagem_paradas.c, banco.intervalos.c
    with motor.connect() as con:
        viagens = []
        for r in con.execute(select(v.id, v.linha_id, v.destino, v.dias, v.trajeto, banco.linhas.c.cor, banco.linhas.c.nome)
                             .join(banco.linhas).where(v.linha_id.in_(config.LINHAS)).order_by(v.id)):
            viagens.append({
                "id": r.id, "linha": r.linha_id, "nome": r.nome, "destino": r.destino, "cor": r.cor, "dias": r.dias,
                "metros": round(json.loads(r.trajeto)[-1][2]),
                "intervalos": dict(con.execute(select(i.hora, i.segundos).where(i.viagem_id == r.id)).all()),
                "paradas": [
                    {"id": x.id, "nome": x.nome, "lat": round(x.lat, 5), "lon": round(x.lon, 5), "metros": round(x.metros)}
                    for x in con.execute(select(p.id, p.nome, p.lat, p.lon, vp.metros)
                                         .join(banco.viagem_paradas, vp.parada_id == p.id)
                                         .where(vp.viagem_id == r.id).order_by(vp.ordem))],
            })
    return viagens


if __name__ == "__main__":
    destino = config.RAIZ / "frontend" / "src" / "demo.json"
    destino.write_text(json.dumps(exportar(banco.conectar()), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(destino, destino.stat().st_size)
