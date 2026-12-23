/**
 * Faz o papel da API na demonstração publicada no GitHub Pages, onde não há servidor.
 * Segue as regras de simulador.py e metricas.py. Linhas, pontos e intervalos prometidos
 * são os oficiais (demo.json); os ônibus são sorteados, e o mesmo dia sempre gera os mesmos.
 */
import type { Espera, Estado, Hora, Onibus, Perto, Saida, TipoDeDia, Viagem, ViagemCompleta } from './api.ts'
import dados from './demo.json' with { type: 'json' }

type Linha = Omit<(typeof dados)[number], 'intervalos'> & { intervalos: Record<string, number> }
type Corrida = { veiculo: string; partida: number; velocidade: number }

const LINHAS = dados as unknown as Linha[]
const DIA = 86400
const DIAS = 28
const TRES_HORAS = 3 * 3600
const FUSO = -3 * 3600 // São Paulo não tem horário de verão desde 2019

const diaDe = (t: number) => Math.floor((t + FUSO) / DIA)
const horaDe = (t: number) => Math.floor(((t + FUSO) % DIA) / 3600)
const semana = (dia: number) => (dia + 3) % 7 // 0 = segunda; 1/1/1970 foi quinta
const tipoDeDia = (dia: number): TipoDeDia => (['sabado', 'domingo'] as const)[semana(dia) - 5] ?? 'util'
const mediana = (v: number[]) => {
  const o = [...v].sort((a, b) => a - b)
  return Math.round((o[Math.floor((o.length - 1) / 2)] + o[Math.ceil((o.length - 1) / 2)]) / 2)
}

function sorteador(semente: string) {
  let h = 2166136261
  for (const c of semente) h = Math.imul(h ^ c.charCodeAt(0), 16777619)
  return () => {
    h = (h + 0x6d2b79f5) | 0
    let t = Math.imul(h ^ (h >>> 15), 1 | h)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function corridas(linha: Linha, dia: number): Corrida[] {
  if (linha.dias[semana(dia)] === '0') return []
  const sorte = sorteador(linha.id + dia)
  const normal = (media: number, desvio: number) =>
    media + desvio * Math.sqrt(-2 * Math.log(1 - sorte())) * Math.cos(2 * Math.PI * sorte())
  const lista: Corrida[] = []
  let segundo = 0
  while (segundo < DIA) {
    const hora = Math.floor(segundo / 3600)
    const intervalo = linha.intervalos[hora]
    if (!intervalo) {
      segundo = (hora + 1) * 3600
      continue
    }
    const pico = [6, 7, 8, 17, 18, 19].includes(hora)
    if (sorte() > (pico ? 0.36 : 0.2))
      lista.push({
        veiculo: String(10000 + Math.floor(sorte() * 20000)),
        partida: dia * DIA - FUSO + segundo + normal(0, intervalo * 0.2),
        velocidade: Math.max(normal(pico ? 4.1 : 5.2, 0.45), 2.8),
      })
    segundo += intervalo
  }
  return lista
}

const sinalHa = (veiculo: string) => (Number(veiculo) % 9 === 0 ? 240 : Number(veiculo) % 40)
const acessivel = (veiculo: string) => Number(veiculo) % 5 !== 0
const chegada = (c: Corrida, metros: number) => Math.floor(c.partida + metros / c.velocidade)

function achar(id: string) {
  const linha = LINHAS.find((l) => l.id === id)
  if (!linha) throw new Error('Linha não encontrada')
  return linha
}
function metrosDe(linha: Linha, parada: string) {
  const p = linha.paradas.find((x) => x.id === parada)
  if (!p) throw new Error('Esse ponto não faz parte dessa linha')
  return p.metros
}
const resumo = ({ id, linha, destino, cor }: Linha): Viagem => ({ id, linha, destino, cor, acompanhada: true })
const hojeEOntem = (linha: Linha, agora: number) => [diaDe(agora) - 1, diaDe(agora)].flatMap((d) => corridas(linha, d))

function buscar(texto: string): Viagem[] {
  const termo = texto.trim().toLowerCase()
  return LINHAS.filter((l) => `${l.linha}|${l.nome}|${l.destino}`.toLowerCase().includes(termo)).map(resumo)
}

function proximas(lat: number, lon: number): Perto[] {
  const pontos = new Map<string, Perto>()
  for (const linha of LINHAS)
    for (const p of linha.paradas) {
      const x = (p.lon - lon) * Math.cos((lat * Math.PI) / 180)
      const metros = Math.round(Math.hypot(x, p.lat - lat) * 111320)
      if (metros > 600) continue
      const ponto = pontos.get(p.id) ?? { id: p.id, nome: p.nome, metros, viagens: [] }
      if (!ponto.viagens.some((v) => v.id === linha.id)) ponto.viagens.push(resumo(linha))
      pontos.set(p.id, ponto)
    }
  return [...pontos.values()].sort((a, b) => a.metros - b.metros).slice(0, 6)
}

function verViagem(id: string): ViagemCompleta {
  const linha = achar(id)
  const volta = LINHAS.find((l) => l.linha === linha.linha && l.id !== id)
  return { ...resumo(linha), volta: volta?.id ?? null, paradas: linha.paradas }
}

function naRua(id: string, agora: number): Onibus[] {
  const linha = achar(id)
  const lista = hojeEOntem(linha, agora)
    .map((c) => ({ veiculo: c.veiculo, acessivel: acessivel(c.veiculo), sinal_ha: sinalHa(c.veiculo), junto: false,
      metros: (agora - sinalHa(c.veiculo) - c.partida) * c.velocidade }))
    .filter((o) => o.metros >= 0 && o.metros < linha.metros)
    .sort((a, b) => a.metros - b.metros)
  const perto = (a?: Onibus, b?: Onibus) => !!a && !!b && b.metros - a.metros < 400
  return lista.map((o, i) => ({ ...o, junto: perto(lista[i - 1], o) || perto(o, lista[i + 1]) }))
}

function espera(id: string, parada: string, agora: number): Espera {
  const linha = achar(id)
  const metros = metrosDe(linha, parada)
  const hoje = diaDe(agora)
  const tipo = tipoDeDia(hoje)
  const passagens = metros === 0 ? [] : Array.from({ length: DIAS + 1 }, (_, d) => corridas(linha, hoje - d))
    .flat().map((c) => chegada(c, metros)).filter((t) => t < agora).sort((a, b) => a - b)
  const medidos = passagens.slice(1).map((t, i) => [t, t - passagens[i]]).filter(([, v]) => v <= TRES_HORAS)
  const prometido = (h: number) => (linha.dias[semana(hoje)] === '0' ? null : (linha.intervalos[h] ?? null))

  const por_hora = Array.from({ length: 24 }, (_, hora): Hora => {
    const v = medidos.filter(([t]) => horaDe(t) === hora && tipoDeDia(diaDe(t)) === tipo).map(([, valor]) => valor)
    const total = v.reduce((a, b) => a + b, 0)
    return v.length < 3 ? { hora, prometido: prometido(hora), real: null, espera: null, medicoes: 0 } : {
      hora, prometido: prometido(hora), real: mediana(v), medicoes: v.length,
      espera: Math.round(v.reduce((a, b) => a + b * b, 0) / (2 * total)),
    }
  })
  const recentes = medidos.filter(([t]) => t > agora - TRES_HORAS).map(([, v]) => v)
  const costume = por_hora[horaDe(agora)].real
  return {
    proximos: hojeEOntem(linha, agora)
      .filter((c) => c.partida <= agora - sinalHa(c.veiculo) && chegada(c, metros) > agora)
      .map((c) => ({ veiculo: c.veiculo, acessivel: acessivel(c.veiculo), sinal_ha: sinalHa(c.veiculo),
        minutos: Math.floor((chegada(c, metros) - agora) / 60) }))
      .sort((a, b) => a.minutos - b.minutos).slice(0, 4),
    prometido: prometido(horaDe(agora)),
    real: recentes.length >= 2 ? { segundos: mediana(recentes), base: 'agora' }
      : costume ? { segundos: costume, base: 'historico' } : null,
    ultima_passagem: passagens[passagens.length - 1] ?? null,
    tipo_de_dia: tipo,
    por_hora,
  }
}

function sair(id: string, parada: string, destino: string, ate: string, agora: number): Saida {
  const linha = achar(id)
  const [de, para] = [metrosDe(linha, parada), metrosDe(linha, destino)]
  if (de >= para) throw new Error('O destino precisa vir depois do ponto de embarque')
  if (de === 0) return null
  const [h, m] = ate.split(':').map(Number)
  let alvo = diaDe(agora) * DIA - FUSO + h * 3600 + m * 60
  if (alvo <= agora) alvo += DIA
  const tipo = tipoDeDia(diaDe(alvo))
  const folgas: number[] = []
  for (let d = 1; d <= DIAS; d++) {
    const fim = alvo - d * DIA
    if (fim > agora || tipoDeDia(diaDe(fim)) !== tipo) continue
    const saidas = hojeEOntem(linha, fim).filter((c) => chegada(c, para) <= fim).map((c) => chegada(c, de))
      .filter((t) => t >= fim - TRES_HORAS)
    folgas.push(saidas.length ? fim - Math.max(...saidas) : TRES_HORAS)
  }
  folgas.sort((a, b) => a - b)
  const segundos = folgas[Math.ceil(0.9 * folgas.length) - 1]
  if (folgas.length < 4 || segundos >= TRES_HORAS) return null
  const minuto = Math.floor(((alvo - segundos + FUSO) % DIA) / 60)
  const dois = (n: number) => String(n).padStart(2, '0')
  return { estar_no_ponto: `${dois(Math.floor(minuto / 60))}:${dois(minuto % 60)}`, minutos: Math.round(segundos / 60),
    dias: folgas.length, tipo_de_dia: tipo }
}

export function responder(url: string, agora = Math.floor(Date.now() / 1000)): unknown {
  const { pathname, searchParams } = new URL(url, 'http://demo')
  const q = (nome: string) => searchParams.get(nome) ?? ''
  const [, , rota, id, extra] = pathname.split('/').map(decodeURIComponent)
  if (rota === 'estado') return { demonstracao: true, ultima_coleta: agora } satisfies Estado
  if (rota === 'linhas') return buscar(q('busca'))
  if (rota === 'paradas') return proximas(Number(q('lat')), Number(q('lon')))
  if (rota === 'viagens') return extra ? naRua(id, agora) : verViagem(id)
  if (rota === 'espera') return espera(q('viagem'), q('parada'), agora)
  if (rota === 'sair') return sair(q('viagem'), q('parada'), q('destino'), q('ate'), agora)
  throw new Error(`Rota desconhecida: ${pathname}`)
}
