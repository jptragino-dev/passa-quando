"""Cliente da API Olho Vivo, da SPTrans."""
from datetime import datetime

import httpx

from . import config
from .rastreador import Posicao

URL = "https://api.olhovivo.sptrans.com.br/v2.1"


def id_viagem(linha: dict) -> str:
    """O sentido 1 ou 2 da API equivale ao final -0 ou -1 na tabela de horários."""
    return f"{linha['c']}-{linha['sl'] - 1}"


def _instante(texto: str) -> int:
    return int(datetime.fromisoformat(texto).timestamp())


class OlhoVivo:
    def __init__(self, token: str = config.TOKEN, transporte: httpx.BaseTransport | None = None):
        self.token = token
        self.http = httpx.Client(base_url=URL, timeout=20, transport=transporte)

    def _get(self, caminho: str, **parametros) -> dict:
        resposta = self.http.get(caminho, params=parametros)
        if resposta.status_code == 401:
            entrada = self.http.post("/Login/Autenticar", params={"token": self.token})
            if entrada.text.strip() != "true":
                raise httpx.HTTPError("A SPTrans recusou o token. Confira SPTRANS_TOKEN no .env.")
            resposta = self.http.get(caminho, params=parametros)
        if resposta.is_error:
            # Sem raise_for_status: a mensagem dele leva a URL, que no login contém o token.
            raise httpx.HTTPError(f"SPTrans respondeu {resposta.status_code} em {caminho}")
        return resposta.json()

    def posicoes(self) -> list[Posicao]:
        return [
            Posicao(str(v["p"]), id_viagem(linha), v["py"], v["px"], _instante(v["ta"]), v["a"])
            for linha in self._get("/Posicao")["l"] for v in linha["vs"]
        ]

    def previsoes(self, parada_id: str, viagem_id: str) -> list[dict]:
        parada = self._get("/Previsao/Parada", codigoParada=parada_id).get("p")
        agora = datetime.now(config.FUSO)
        proximos = []
        for linha in (parada or {}).get("l", []):
            if id_viagem(linha) != viagem_id:
                continue
            for v in linha["vs"]:
                hora, minuto = map(int, v["t"].split(":"))
                falta = (hora * 60 + minuto - agora.hour * 60 - agora.minute) % 1440
                proximos.append({
                    "veiculo": str(v["p"]), "acessivel": v["a"],
                    "minutos": 0 if falta > 1380 else falta,  # previsão que acabou de vencer
                    "sinal_ha": max(int(agora.timestamp()) - _instante(v["ta"]), 0),
                })
        return sorted(proximos, key=lambda p: p["minutos"])
