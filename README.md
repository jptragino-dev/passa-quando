# 🚌 Passa Quando?

[![CI](https://github.com/jptragino-dev/passa-quando/actions/workflows/ci.yml/badge.svg)](https://github.com/jptragino-dev/passa-quando/actions/workflows/ci.yml)

**Quanto tempo prometem, quanto tempo leva de verdade e que horas sair de casa** para pegar o ônibus em São Paulo.

🌐 **[Abrir a demonstração](https://jptragino-dev.github.io/passa-quando/)**, com 6 linhas e ônibus simulados.

![Letreiro de LED com o tempo até o próximo ônibus, ao lado do gráfico de intervalo prometido e real](docs/site.png)

> **Os números da imagem são simulados.** Sem um token da SPTrans, o projeto roda em modo de demonstração:
> linhas, pontos e intervalos prometidos são os oficiais; os ônibus e as medições, não. O site avisa isso na tela.

## O problema

A demora foi a principal queixa sobre os ônibus municipais de São Paulo em 2025: **19.310 reclamações, 40% do total**.
Um passageiro da linha 178L-10 resume: o aplicativo "mostra intervalos de 15 minutos", mas o ônibus passa a cada meia hora
([Folhapress, abril de 2026](https://www.acessa.com/noticias/2026/04/321109-linha-de-onibus-da-zona-norte-lidera-queixas-de-passageiros-em-sao-paulo.html)).

| Reclamação | O que o site faz |
|---|---|
| "O app promete e não cumpre" | Compara o intervalo oficial com o medido, hora a hora |
| "Nunca sei que horas sair" | Calcula o horário que teria dado certo em 9 de cada 10 dias |
| "O ônibus do app não existe" | Avisa quando o GPS do veículo está parado |
| "Vêm dois juntos e depois nenhum" | Mostra os ônibus colados e o maior trecho vazio da linha |
| "Reclamar não adianta" | Monta o texto para o SP156 com linha, ponto, horário e intervalo medido |

## Como funciona

```mermaid
flowchart LR
    A[Tabela oficial<br>GTFS da SPTrans] --> B[gtfs.py]
    C[GPS dos ônibus<br>API Olho Vivo] -->|a cada minuto| D[coletor.py]
    D --> E[rastreador.py<br>posição → passagem no ponto]
    B --> F[(PostgreSQL)]
    E --> F
    F --> G[metricas.py] --> H[API<br>FastAPI] --> I[Site<br>React + TypeScript]
```

### Decisões que importam

- **De posição para passagem.** O GPS chega uma vez por minuto, e o ônibus anda centenas de metros nesse tempo. O
  [`rastreador`](backend/passaquando/rastreador.py) projeta cada posição no traçado da linha e interpola a hora em que ele
  passou em cada ponto. Recuo de GPS, saltos impossíveis, desvios e ruas usadas na ida e na volta têm teste próprio.
- **A espera não é metade do intervalo.** Chega mais gente ao ponto durante os intervalos longos. Com ônibus a cada 5 e 25 min,
  a espera média é de 10,8 min, e não 7,5. A conta está em [`metricas.py`](backend/passaquando/metricas.py).
- **Falha do coletor não vira atraso.** Cada coleta é registrada. Intervalos que cruzam um período sem coleta são descartados.
- **Sem dados, sem resposta.** O site não sugere horário de saída com menos de quatro dias medidos.
- **O token fica no servidor.** O navegador só fala com a API do projeto.

## Como rodar

```bash
docker compose up --build        # http://localhost:8000
```

Para ver ônibus reais, [cadastre-se na SPTrans](https://www.sptrans.com.br/desenvolvedores/), copie `.env.example` para `.env`
e cole o token em `SPTRANS_TOKEN`. Se você já rodou a demonstração no Docker, apague o banco
dela antes (`docker compose down -v`), para não misturar medições simuladas com reais.

<details>
<summary>Sem Docker (Python 3.12+ e Node 22+)</summary>

```bash
cd frontend && npm ci && npm run build && cd ../backend
pip install -e .
python -m passaquando.gtfs       # baixa e importa a tabela oficial
python -m passaquando.coletor    # deixe rodando
uvicorn passaquando.api:app      # em outro terminal
```
</details>

Testes: `cd backend && pip install pytest && pytest`. O CI roda tudo em SQLite e em PostgreSQL e sobe o Docker completo.

## Demonstração no GitHub Pages

O GitHub Pages não roda servidor. Lá, [`demo.ts`](frontend/src/demo.ts) responde no lugar da API, com as mesmas regras e os dados
oficiais de 6 linhas. Para atualizar esses dados depois de importar a tabela: `python -m passaquando.exportar_demo`.

## Limitações

- O cliente do Olho Vivo segue a documentação e é testado com respostas de exemplo, mas ainda não rodou com um token real.
  Em especial, falta confirmar que os sentidos 1 e 2 da API equivalem aos finais 0 e 1 da tabela.
- O histórico cobre só as linhas de `LINHAS`. A cidade toda geraria milhões de passagens por dia.
- O ponto de partida não tem histórico: o ônibus já aparece no GPS depois dele.
- Em algumas linhas, a tabela oficial traz o mesmo intervalo todos os dias, inclusive aos domingos.
- A documentação consultada não traz lotação, e não dá para saber se o motorista ignorou o sinal.

Projeto independente, sem vínculo com a SPTrans. Licença [MIT](LICENSE).
