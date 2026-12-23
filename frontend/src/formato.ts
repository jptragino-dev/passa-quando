import type { TipoDeDia } from './api'

export const minutos = (segundos: number) => Math.max(Math.round(segundos / 60), 1)

export const horario = (segundos: number) =>
  new Date(segundos * 1000).toLocaleTimeString('pt-BR', {
    hour: '2-digit', minute: '2-digit', timeZone: 'America/Sao_Paulo',
  })

export const km = (metros: number) =>
  `${(metros / 1000).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} km`

export const DIAS: Record<TipoDeDia, string> = { util: 'dias úteis', sabado: 'sábados', domingo: 'domingos' }

/** Preto ou branco, o que tiver mais contraste com a cor da linha. */
export function textoSobre(cor: string) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(cor.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  const luz = 0.2126 * r + 0.7152 * g + 0.0722 * b
  return 1.05 / (luz + 0.05) >= (luz + 0.05) / 0.05 ? '#ffffff' : '#000000'
}
