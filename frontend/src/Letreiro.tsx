import { useEffect, useRef } from 'react'

type Linha = { texto: string; altura: number }
const FOLGA = 2 // pontos apagados em volta de cada linha

/** Converte texto em pontos: desenha pequeno, fora da tela, e lê quais pixels acenderam. */
function pontos({ texto, altura }: Linha) {
  const tela = document.createElement('canvas')
  const fonte = `700 ${Math.round(altura * 1.32)}px "Arial Narrow", Arial, sans-serif`
  let c = tela.getContext('2d', { willReadFrequently: true })!
  c.font = fonte
  tela.width = Math.max(Math.ceil(c.measureText(texto).width), 1)
  tela.height = altura + 5
  c = tela.getContext('2d', { willReadFrequently: true })!
  c.font = fonte
  c.fillText(texto, 0, altura + 3)
  const { data } = c.getImageData(0, 0, tela.width, tela.height)
  return { largura: tela.width, altura: tela.height, aceso: (x: number, y: number) => data[(y * tela.width + x) * 4 + 3] > 120 }
}

/** Painel de LED como o da frente do ônibus. Texto que não cabe corre para o lado. */
export function Letreiro({ linhas, leitura }: { linhas: Linha[]; leitura: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const chave = JSON.stringify(linhas)

  useEffect(() => {
    const tela = ref.current!
    const textos = (JSON.parse(chave) as Linha[]).map(pontos)
    const parado = matchMedia('(prefers-reduced-motion: reduce)').matches
    const totalY = textos.reduce((soma, t) => soma + t.altura + FOLGA, FOLGA)
    let quadro = 0
    let anterior = -1

    const desenhar = (passo: number) => {
      const largura = tela.clientWidth
      const colunas = Math.min(Math.max(Math.floor(largura / 3), 96), 150)
      const p = (largura * devicePixelRatio) / colunas
      tela.width = Math.round(largura * devicePixelRatio)
      tela.height = Math.round(totalY * p)
      const c = tela.getContext('2d')!
      const pintar = (cor: string, alvo: (x: number, y: number) => boolean) => {
        c.fillStyle = cor
        c.beginPath()
        for (let y = 0; y < totalY; y++)
          for (let x = 0; x < colunas; x++)
            if (alvo(x, y)) {
              c.moveTo((x + 0.9) * p, (y + 0.5) * p)
              c.arc((x + 0.5) * p, (y + 0.5) * p, p * 0.4, 0, 7)
            }
        c.fill()
      }
      const acesos = new Set<number>()
      let topo = FOLGA
      for (const t of textos) {
        const util = colunas - 2 * FOLGA
        const corre = t.largura > util && !parado
        const volta = t.largura + 24
        for (let y = 0; y < t.altura; y++)
          for (let x = 0; x < util; x++) {
            const origem = corre ? (x + Math.max(passo - 30, 0)) % volta : x
            if (origem < t.largura && t.aceso(origem, y)) acesos.add((topo + y) * colunas + x + FOLGA)
          }
        topo += t.altura + FOLGA
      }
      pintar('#241b0c', (x, y) => !acesos.has(y * colunas + x))
      pintar('#ffb000', (x, y) => acesos.has(y * colunas + x))
      return textos.some((t) => t.largura > colunas - 2 * FOLGA) && !parado
    }

    const inicio = performance.now()
    const animar = (agora: number) => {
      const passo = Math.floor((agora - inicio) / 45)
      if (passo !== anterior) {
        anterior = passo
        if (!desenhar(passo)) return
      }
      quadro = requestAnimationFrame(animar)
    }
    const observador = new ResizeObserver(() => {
      cancelAnimationFrame(quadro)
      anterior = -1
      quadro = requestAnimationFrame(animar)
    })
    observador.observe(tela.parentElement!)
    return () => {
      observador.disconnect()
      cancelAnimationFrame(quadro)
    }
  }, [chave])

  return (
    <div className="letreiro">
      <canvas ref={ref} aria-hidden="true" />
      <p className="so-leitor" aria-live="polite">{leitura}</p>
    </div>
  )
}
