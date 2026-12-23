import { useState } from 'react'
import { caminho, useApi, type Espera, type Onibus, type Saida, type ViagemCompleta } from './api'
import { DIAS, horario, km, minutos } from './formato'

export function Proximos({ espera }: { espera: Espera }) {
  const lista = espera.proximos
  return (
    <section>
      <h2>Próximos ônibus</h2>
      {!lista && <p role="alert">A SPTrans não está respondendo agora. A espera medida abaixo continua valendo.</p>}
      {lista?.length === 0 && <p>Nenhum ônibus a caminho deste ponto aparece no GPS.</p>}
      <ol className="proximos">
        {lista?.map((p) => (
          <li key={p.veiculo}>
            <strong>{p.minutos < 1 ? 'Chegando' : `${p.minutos} min`}</strong>
            <span>
              Carro {p.veiculo}{!p.acessivel && ', sem acessibilidade'}
              {p.sinal_ha > 150 && <em>GPS parado há {minutos(p.sinal_ha)} min. Pode não ser confiável.</em>}
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}

const ALTURA = 150
export function PrometidoReal({ espera }: { espera: Espera }) {
  const { prometido, real } = espera
  const horas = espera.por_hora.filter((h) => h.hora >= 4)
  const agora = Number(new Date().toLocaleString('en-US', { hour: 'numeric', hourCycle: 'h23', timeZone: 'America/Sao_Paulo' }))
  const [escolhida, setEscolhida] = useState(agora)
  const foco = espera.por_hora[escolhida]
  const maximo = Math.max(...horas.flatMap((h) => [h.real ?? 0, h.prometido ?? 0]), 1)
  const y = (v: number) => (v / maximo) * ALTURA

  return (
    <section>
      <h2>
        {prometido ? `Prometem um a cada ${minutos(prometido)} min.` : 'Não há ônibus previsto para esta hora.'}{' '}
        {real && (real.base === 'agora' ? `Está passando a cada ${minutos(real.segundos)}.`
          : `Costuma passar a cada ${minutos(real.segundos)}.`)}
      </h2>
      {horas.some((h) => h.real) ? (
        <>
          <p className="legenda">
            <span><i className="amostra barra" />Intervalo real</span>
            <span><i className="amostra traco" />Prometido pela SPTrans</span>
          </p>
          <p className="escala" aria-hidden="true">{minutos(maximo)} min</p>
          <div className="grafico" role="group" aria-label={`Intervalo por hora em ${DIAS[espera.tipo_de_dia]}`}>
            {horas.map((h) => (
              <button key={h.hora} type="button" aria-pressed={h.hora === escolhida} onClick={() => setEscolhida(h.hora)}
                aria-label={`${h.hora}h: real ${h.real ? `${minutos(h.real)} min` : 'sem medição'}, prometido ${h.prometido ? `${minutos(h.prometido)} min` : 'nenhum'}`}>
                <span className="coluna" style={{ height: ALTURA }}>
                  {h.real && <span className="barra" style={{ height: y(h.real) }} />}
                  {h.prometido && <span className="traco" style={{ bottom: y(h.prometido) }} />}
                </span>
                <span className="hora">{h.hora % 4 === 0 ? `${h.hora}h` : ''}</span>
              </button>
            ))}
          </div>
          <p aria-live="polite">
            {foco.real && foco.espera
              ? `Às ${foco.hora}h, nos ${DIAS[espera.tipo_de_dia]}: um ônibus a cada ${minutos(foco.real)} min. Quem chega sem olhar o horário espera ${minutos(foco.espera)} min, em média.`
              : `Às ${foco.hora}h ainda não há medições suficientes.`}
          </p>
        </>
      ) : (
        <p>Ainda não há medições neste ponto. O histórico cobre só as linhas da página inicial e não inclui o ponto de partida.</p>
      )}
    </section>
  )
}

function resumoDaRua(onibus: Onibus[], total: number) {
  if (!onibus.length) return 'Nenhum ônibus na rua agora.'
  const na = onibus.length === 1 ? '1 ônibus na rua agora.' : `${onibus.length} ônibus na rua agora.`
  const marcos = [0, ...onibus.map((o) => o.metros), total]
  const buraco = Math.max(...marcos.slice(1).map((m, i) => m - marcos[i]))
  const juntos = onibus.filter((o) => o.junto).length
  return `${na} ${juntos ? `${juntos} deles andam colados. ` : ''}O maior trecho vazio tem ${km(buraco)}.`
}

export function NaRua({ viagem, parada }: { viagem: ViagemCompleta; parada: string }) {
  const { dados: onibus } = useApi<Onibus[]>(`/api/viagens/${encodeURIComponent(viagem.id)}/onibus`, 30000)
  if (!viagem.acompanhada || !onibus) return null
  const total = viagem.paradas[viagem.paradas.length - 1].metros
  const ponto = viagem.paradas.find((p) => p.id === parada)
  const x = (metros: number) => `${Math.min((metros / total) * 100, 100)}%`
  return (
    <section>
      <h2>Onde eles estão</h2>
      <p>{resumoDaRua(onibus, total)}</p>
      <div className="rua" aria-hidden="true">
        <div className="via">
          {ponto && <span className="voce" style={{ left: x(ponto.metros) }}>Você</span>}
          {onibus.map((o) => <span key={o.veiculo} className={o.junto ? 'carro junto' : 'carro'} style={{ left: x(o.metros) }} />)}
        </div>
        <p><span>{viagem.paradas[0].nome}</span><span>{viagem.destino}</span></p>
      </div>
    </section>
  )
}

export function QueHorasSair({ viagem, parada }: { viagem: ViagemCompleta; parada: string }) {
  const posicao = viagem.paradas.findIndex((p) => p.id === parada)
  const destinos = viagem.paradas.slice(posicao + 1)
  const [destino, setDestino] = useState(destinos[destinos.length - 1]?.id ?? '')
  const [ate, setAte] = useState('08:00')
  const url = ate && destino ? caminho('sair', { viagem: viagem.id, parada, destino, ate }) : null
  const { dados, erro } = useApi<Saida>(url)
  if (!viagem.acompanhada || !destinos.length) return null
  return (
    <section>
      <h2>Que horas sair de casa</h2>
      <div className="campos">
        <label>Vou descer em
          <select value={destino} onChange={(e) => setDestino(e.target.value)}>
            {destinos.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
          </select>
        </label>
        <label>Preciso chegar até
          <input type="time" value={ate} onChange={(e) => setAte(e.target.value)} />
        </label>
      </div>
      <div aria-live="polite">
        {dados && (
          <>
            <p className="resposta">Esteja no ponto às <strong>{dados.estar_no_ponto}</strong></p>
            <p>São {dados.minutos} min de antecedência, contando a espera e a viagem. Teria dado certo em pelo menos 9 de cada 10 dos últimos {dados.dias} {DIAS[dados.tipo_de_dia]}.</p>
          </>
        )}
        {dados === null && <p>Ainda não há dias suficientes medidos para responder com segurança neste horário.</p>}
        {erro && !dados && <p role="alert">Não deu para calcular. Tente outro ponto de descida.</p>}
      </div>
    </section>
  )
}

export function Reclamar({ viagem, parada, espera, demonstracao }: {
  viagem: ViagemCompleta; parada: string; espera: Espera; demonstracao: boolean
}) {
  const [copiado, setCopiado] = useState('')
  const { prometido, real, ultima_passagem } = espera
  const ponto = viagem.paradas.find((p) => p.id === parada)
  if (!ponto || !prometido || real?.base !== 'agora' || minutos(real.segundos) <= minutos(prometido)) return null
  const agora = Date.now() / 1000
  const texto = [
    demonstracao && 'EXEMPLO COM DADOS SIMULADOS, NÃO ENVIAR.',
    `Reclamo da demora da linha ${viagem.linha}, sentido ${viagem.destino}, no ponto ${ponto.nome} (código ${ponto.id}).`,
    `Em ${new Date().toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo' })}, às ${horario(agora)}, o intervalo programado era de ${minutos(prometido)} minutos, mas nas últimas 3 horas os ônibus passaram a cada ${minutos(real.segundos)} minutos.`,
    ultima_passagem && `O último passou às ${horario(ultima_passagem)}.`,
    'Os horários foram medidos pelo GPS público da SPTrans. Peço a fiscalização do cumprimento das viagens programadas.',
  ].filter(Boolean).join(' ')
  const copiar = () => navigator.clipboard.writeText(texto).then(
    () => setCopiado('Texto copiado.'), () => setCopiado('Não deu para copiar. Selecione o texto acima.'))
  return (
    <section>
      <h2>Reclame com os números na mão</h2>
      <p className="carta">{texto}</p>
      <div className="acoes">
        <button type="button" className="primario" onClick={copiar}>Copiar texto</button>
        {!demonstracao && <a href="https://sp156.prefeitura.sp.gov.br/" target="_blank" rel="noreferrer">Abrir o SP156</a>}
        <span role="status">{copiado}</span>
      </div>
    </section>
  )
}
