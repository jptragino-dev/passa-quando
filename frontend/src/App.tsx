import { useEffect, useState, type CSSProperties } from 'react'
import { caminho, useApi, type Espera, type Estado, type ViagemCompleta } from './api'
import { Busca } from './Busca'
import { textoSobre } from './formato'
import { Letreiro } from './Letreiro'
import { NaRua, PrometidoReal, Proximos, QueHorasSair, Reclamar } from './Paineis'

const COR_INICIAL = '#002F6C'

const lerEndereco = () => {
  const q = new URLSearchParams(location.search)
  return { viagem: q.get('linha'), parada: q.get('ponto') }
}

function painel(viagem?: ViagemCompleta, parada?: string | null, espera?: Espera) {
  if (!viagem) return { grande: 'PASSA QUANDO?', leitura: 'Passa quando?' }
  if (!parada) return { grande: 'QUAL PONTO?', leitura: 'Escolha o ponto' }
  if (!espera) return { grande: '. . .', leitura: 'Carregando' }
  if (!espera.proximos) return { grande: 'SEM SINAL', leitura: 'A SPTrans não está respondendo' }
  const [proximo] = espera.proximos
  if (!proximo) return { grande: 'SEM ÔNIBUS', leitura: 'Nenhum ônibus a caminho deste ponto' }
  if (proximo.minutos < 1) return { grande: 'CHEGANDO', leitura: 'O ônibus está chegando' }
  return { grande: `${proximo.minutos} MIN`, leitura: `O próximo passa em ${proximo.minutos} minutos` }
}

export default function App() {
  const [{ viagem: viagemId, parada }, setEndereco] = useState(lerEndereco)
  const estado = useApi<Estado>('/api/estado', 60000)
  const { dados: viagem, erro } = useApi<ViagemCompleta>(viagemId && `/api/viagens/${encodeURIComponent(viagemId)}`)
  const { dados: espera, erro: semEspera } = useApi<Espera>(
    viagemId && parada ? caminho('espera', { viagem: viagemId, parada }) : null, 30000)

  useEffect(() => {
    const voltar = () => setEndereco(lerEndereco())
    addEventListener('popstate', voltar)
    return () => removeEventListener('popstate', voltar)
  }, [])

  const ir = (novaViagem?: string | null, novaParada?: string) => {
    const q = new URLSearchParams()
    if (novaViagem) q.set('linha', novaViagem)
    if (novaParada) q.set('ponto', novaParada)
    history.pushState(null, '', q.size ? `?${q}` : location.pathname)
    setEndereco(lerEndereco())
    scrollTo(0, 0)
  }

  const cor = viagem?.cor ?? COR_INICIAL
  const { grande, leitura } = painel(viagem, parada, espera)
  const demonstracao = estado.dados?.demonstracao ?? false
  return (
    <div className="pagina" style={{ '--linha': cor, '--sobre-linha': textoSobre(cor) } as CSSProperties}>
      <header className="frente">
        <h1><a href={import.meta.env.BASE_URL} onClick={(e) => { e.preventDefault(); ir() }}>Passa Quando?</a></h1>
        <Letreiro leitura={leitura} linhas={viagem
          ? [{ texto: `${viagem.linha} ${viagem.destino.toUpperCase()}`, altura: 10 }, { texto: grande, altura: 21 }]
          : [{ texto: grande, altura: 10 }]} />
        {viagem ? (
          <div className="ponto">
            <label htmlFor="ponto">{parada ? 'No ponto' : 'Em qual ponto você está?'}</label>
            <select id="ponto" value={parada ?? ''} onChange={(e) => ir(viagem.id, e.target.value)}>
              <option value="" disabled>Escolha o ponto</option>
              {viagem.paradas.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}
            </select>
            <div className="trocas">
              {viagem.volta && <button type="button" onClick={() => ir(viagem.volta)}>Inverter o sentido</button>}
              <button type="button" onClick={() => ir()}>Trocar de linha</button>
            </div>
          </div>
        ) : (
          <p className="chamada">Veja quanto tempo prometem, quanto tempo leva de verdade e que horas sair de casa.</p>
        )}
        {demonstracao && (
          <p className="demo">Demonstração: os ônibus e as medições são simulados. Linhas, pontos e intervalos prometidos são os oficiais da SPTrans.</p>
        )}
      </header>

      <main>
        {!viagemId && <Busca escolher={ir} />}
        {erro && !viagem && <p role="alert">Não encontramos essa linha. <button type="button" className="secundario" onClick={() => ir()}>Buscar outra</button></p>}
        {semEspera && !espera && <p role="alert">Não deu para carregar este ponto. Tentamos de novo a cada 30 segundos.</p>}
        {viagem && !parada && <p>Escolha o ponto para ver quando passa o próximo.</p>}
        {viagem && parada && espera && (
          <div key={`${viagem.id}${parada}`}>
            <Proximos espera={espera} />
            <PrometidoReal espera={espera} />
            <NaRua viagem={viagem} parada={parada} />
            <QueHorasSair viagem={viagem} parada={parada} />
            <Reclamar viagem={viagem} parada={parada} espera={espera} demonstracao={demonstracao} />
          </div>
        )}
        <footer>
          <p>Horários e pontos: tabela oficial da SPTrans. Projeto independente, sem vínculo com a SPTrans.</p>
          <p>Feito por <a href="https://github.com/jptragino-dev">João Pedro Tragino</a>. <a href="https://github.com/jptragino-dev/passa-quando">Código no GitHub</a>.</p>
        </footer>
      </main>
    </div>
  )
}
