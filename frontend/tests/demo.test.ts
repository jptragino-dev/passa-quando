import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Espera, Onibus, Saida, Viagem, ViagemCompleta } from '../src/api.ts'
import { responder } from '../src/demo.ts'

const QUARTA = Date.parse('2026-12-23T12:00:00-03:00') / 1000
const DOMINGO = Date.parse('2026-12-27T12:00:00-03:00') / 1000
const ver = <T>(url: string, agora = QUARTA) => responder(url, agora) as T
const linhas = ver<Viagem[]>('/api/linhas?busca=')

test('busca pelo número e pelo destino', () => {
  assert.equal(linhas.length, 12)
  assert.equal(ver<Viagem[]>('/api/linhas?busca=178l').length, 2)
  assert.equal(ver<Viagem[]>('/api/linhas?busca=zzz').length, 0)
})

test('todos os pontos de todas as linhas respondem com números coerentes', () => {
  for (const { id } of linhas) {
    const { paradas } = ver<ViagemCompleta>(`/api/viagens/${id}`)
    for (const p of paradas.slice(1)) {
      const e = ver<Espera>(`/api/espera?viagem=${id}&parada=${p.id}`)
      assert.equal(e.tipo_de_dia, 'util')
      assert.ok(e.proximos!.every((x) => x.minutos >= 0 && x.minutos < 240))
      assert.ok(e.por_hora.some((h) => h.real))
      assert.ok(e.ultima_passagem! < QUARTA)
    }
  }
})

test('o real fica acima do prometido, porque parte das viagens não sai', () => {
  const { paradas } = ver<ViagemCompleta>('/api/viagens/178L-10-0')
  const horas = ver<Espera>(`/api/espera?viagem=178L-10-0&parada=${paradas[20].id}`).por_hora.filter((h) => h.real && h.prometido)
  const soma = (k: 'real' | 'prometido') => horas.reduce((a, h) => a + h[k]!, 0)
  assert.ok(soma('real') > soma('prometido'))
})

test('horário de saída vale em dia útil e em domingo, e recusa destino anterior', () => {
  const { paradas } = ver<ViagemCompleta>('/api/viagens/178L-10-0')
  const url = (a: number, b: number) => `/api/sair?viagem=178L-10-0&parada=${paradas[a].id}&destino=${paradas[b].id}&ate=08:00`
  const util = ver<Saida>(url(20, 45))!
  assert.match(util.estar_no_ponto, /^0[5-7]:\d\d$/)
  assert.equal(util.tipo_de_dia, 'util')
  assert.equal(ver<Saida>(url(20, 45), DOMINGO - 6 * 3600)!.tipo_de_dia, 'domingo')
  assert.throws(() => ver(url(20, 10)))
})

test('ônibus na rua ficam dentro da linha', () => {
  const { paradas } = ver<ViagemCompleta>('/api/viagens/971D-10-0')
  const onibus = ver<Onibus[]>('/api/viagens/971D-10-0/onibus')
  assert.ok(onibus.length > 0)
  assert.ok(onibus.every((o) => o.metros >= 0 && o.metros < paradas[paradas.length - 1].metros + 1000))
})
