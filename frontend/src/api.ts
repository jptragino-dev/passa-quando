import { useEffect, useState } from 'react'

export type Viagem = { id: string; linha: string; destino: string; cor: string; acompanhada: boolean }
export type Parada = { id: string; nome: string; metros: number }
export type ViagemCompleta = Viagem & { volta: string | null; paradas: Parada[] }
export type Perto = { id: string; nome: string; metros: number; viagens: Viagem[] }
export type Onibus = { veiculo: string; metros: number; acessivel: boolean; sinal_ha: number; junto: boolean }
export type Proximo = { veiculo: string; acessivel: boolean; minutos: number; sinal_ha: number }
export type Hora = { hora: number; prometido: number | null; real: number | null; espera: number | null; medicoes: number }
export type Espera = {
  proximos: Proximo[] | null
  prometido: number | null
  real: { segundos: number; base: 'agora' | 'historico' } | null
  ultima_passagem: number | null
  tipo_de_dia: TipoDeDia
  por_hora: Hora[]
}
export type TipoDeDia = 'util' | 'sabado' | 'domingo'
export type Saida = { estar_no_ponto: string; minutos: number; dias: number; tipo_de_dia: TipoDeDia } | null
export type Estado = { demonstracao: boolean; ultima_coleta: number | null }

export const caminho = (rota: string, parametros: Record<string, string>) =>
  `/api/${rota}?${new URLSearchParams(parametros)}`

async function pedir(url: string, signal: AbortSignal): Promise<unknown> {
  if (import.meta.env.VITE_DEMO) return (await import('./demo')).responder(url)
  const r = await fetch(url, { signal })
  if (!r.ok) throw new Error(String(r.status))
  return r.json()
}

type Resposta<T> = { url: string | null; dados?: T; erro?: boolean }

/** Busca `url` e repete a cada `repetir` ms. Mantém o último dado se uma repetição falhar. */
export function useApi<T>(url: string | null, repetir = 0) {
  const [resposta, definir] = useState<Resposta<T>>({ url: null })
  useEffect(() => {
    if (!url) return
    const controle = new AbortController()
    const buscar = async () => {
      try {
        const dados = (await pedir(url, controle.signal)) as T
        if (!controle.signal.aborted) definir({ url, dados })
      } catch {
        if (!controle.signal.aborted)
          definir((antes) => ({ url, erro: true, dados: antes.url === url ? antes.dados : undefined }))
      }
    }
    buscar()
    const relogio = repetir ? setInterval(buscar, repetir) : undefined
    return () => {
      controle.abort()
      clearInterval(relogio)
    }
  }, [url, repetir])
  return resposta.url === url ? resposta : { url }
}
