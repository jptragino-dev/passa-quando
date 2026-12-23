import { useDeferredValue, useState } from 'react'
import { caminho, useApi, type Perto, type Viagem } from './api'
import { textoSobre } from './formato'

const DEMO = import.meta.env.VITE_DEMO

type Escolher = (viagem: string, parada?: string) => void

function ItemLinha({ viagem, aoEscolher }: { viagem: Viagem; aoEscolher: () => void }) {
  return (
    <li>
      <button type="button" className="item-linha" onClick={aoEscolher}>
        <span className="placa" style={{ background: viagem.cor, color: textoSobre(viagem.cor) }}>{viagem.linha}</span>
        <span>{viagem.destino}</span>
      </button>
    </li>
  )
}

export function Busca({ escolher }: { escolher: Escolher }) {
  const [texto, setTexto] = useState('')
  const [local, setLocal] = useState<{ lat: string; lon: string } | null>(null)
  const [aviso, setAviso] = useState('')
  const busca = useDeferredValue(texto.trim())
  const linhas = useApi<Viagem[]>(caminho('linhas', { busca }))
  const perto = useApi<Perto[]>(local && caminho('paradas/proximas', local))

  const localizar = () => {
    setAviso('Procurando sua localização…')
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setAviso('')
        setLocal({ lat: coords.latitude.toFixed(5), lon: coords.longitude.toFixed(5) })
      },
      () => setAviso('Não deu para ver sua localização. Libere o acesso no navegador ou busque pela linha.'),
      { timeout: 10000 },
    )
  }

  return (
    <div className="busca">
      <label htmlFor="busca">Qual ônibus você pega?</label>
      <input id="busca" type="search" value={texto} autoComplete="off" placeholder="178L ou Clínicas"
        onChange={(e) => setTexto(e.target.value)} />
      <button type="button" className="secundario" onClick={localizar}>Ver pontos perto de mim</button>
      {aviso && <p role="status">{aviso}</p>}
      {perto.dados?.length === 0 && <p role="status">{DEMO ? 'Nenhum ponto das linhas da demonstração' : 'Nenhum ponto de ônibus municipal'} a menos de 600 m de você.</p>}

      {!busca && perto.dados?.map((p) => (
        <section key={p.id}>
          <h2>{p.nome}, a {p.metros} m</h2>
          <ul className="lista-linhas">
            {p.viagens.map((v) => <ItemLinha key={v.id} viagem={v} aoEscolher={() => escolher(v.id, p.id)} />)}
          </ul>
        </section>
      ))}

      <section>
        <h2>{busca ? 'Linhas encontradas' : 'Linhas com histórico de espera'}</h2>
        {linhas.erro && <p role="alert">Não deu para carregar as linhas. Confira sua internet e recarregue a página.</p>}
        {linhas.dados?.length === 0 && <p>Nenhuma linha com “{busca}”. {DEMO ? 'A demonstração tem 6 linhas. Apague a busca para ver todas.' : 'Tente só o número, como 971D.'}</p>}
        <ul className="lista-linhas">
          {linhas.dados?.map((v) => <ItemLinha key={v.id} viagem={v} aoEscolher={() => escolher(v.id)} />)}
        </ul>
      </section>
    </div>
  )
}
