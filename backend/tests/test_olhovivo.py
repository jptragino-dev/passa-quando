import httpx
import pytest

from passaquando.olhovivo import OlhoVivo

POSICAO = {"hr": "11:30", "l": [{"c": "5015-10", "cl": 33887, "sl": 2, "lt0": "METRÔ JABAQUARA",
           "lt1": "JD. SÃO JORGE", "qv": 1, "vs": [{"p": 68021, "a": True, "ta": "2017-05-12T14:30:37Z",
           "py": -23.6787, "px": -46.6567}]}]}


def servidor(login):
    logado = False

    def responder(pedido):
        nonlocal logado
        if pedido.url.path.endswith("/Login/Autenticar"):
            logado = login == "true"
            return httpx.Response(200, text=login)
        return httpx.Response(200, json=POSICAO) if logado else httpx.Response(401)
    return httpx.MockTransport(responder)


def test_entra_sozinho_e_le_posicoes():
    p, = OlhoVivo("segredo", servidor("true")).posicoes()
    assert (p.veiculo, p.viagem_id, p.quando) == ("68021", "5015-10-1", 1494599437)


def test_token_recusado_avisa_sem_expor_o_token():
    with pytest.raises(httpx.HTTPError, match="recusou") as erro:
        OlhoVivo("segredo", servidor("false")).posicoes()
    assert "segredo" not in str(erro.value)
