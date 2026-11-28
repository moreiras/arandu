// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Link } from '../components/layout/LinkDatado'
import { SITE } from '../lib/site'

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? ''

interface Pedido { cliente: string | null; host: string | null; recurso: string; registrado_em?: string | null; aviso_nome?: boolean }

const dataBr = (d: string) => d.split('-').reverse().join('/')

/** Erros do pedido em que a API não pode devolver a resposta ao aplicativo (RFC 6749, 4.1.2.1): a explicação fica aqui. */
const ERROS: Record<string, string> = {
  cliente: 'O aplicativo que pediu a conexão não está registrado neste site. Volte a ele e tente conectar de novo.',
  redirect: 'O endereço de retorno do aplicativo não confere com o que ele registrou. Por segurança, a conexão não continua.',
  pedido: 'O pedido de conexão veio com parâmetros inválidos. Volte ao aplicativo e tente de novo.',
}

async function postar<T>(caminho: string, corpo: unknown, acao = false): Promise<T> {
  const r = await fetch(`${BASE}/oauth/${caminho}`, {
    method: 'POST', credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(acao ? { 'X-Arandu-Acao': '1' } : {}) },
    body: JSON.stringify(corpo),
  })
  if (!r.ok) throw new Error(r.status === 401 ? 'login' : r.status === 404 ? 'expirado' : `HTTP ${r.status}`)
  return r.json()
}

/** `/autorizar` — consentimento do OAuth do MCP: quem pede, para onde a resposta volta, e os botões Autorizar e Negar. */
export function Autorizar() {
  const [params] = useSearchParams()
  const pedido = params.get('pedido') || ''
  const erro = params.get('erro')
  const [enviando, setEnviando] = useState(false)
  const [falha, setFalha] = useState<string | null>(null)
  const q = useQuery<Pedido>({ queryKey: ['oauth-pedido', pedido], queryFn: () => postar<Pedido>('pedido', { pedido }), enabled: !!pedido && !erro, retry: false, staleTime: Infinity })

  async function decidir(autorizar: boolean) {
    setEnviando(true)
    setFalha(null)
    try {
      const { redirect } = await postar<{ redirect: string }>('consentimento', { pedido, autorizar }, true)
      window.location.assign(redirect)
    } catch (e) {
      setEnviando(false)
      setFalha((e as Error).message === 'expirado' ? 'O pedido expirou. Volte ao aplicativo e tente conectar de novo.' : 'Não foi possível registrar a sua decisão agora. Tente de novo.')
    }
  }

  let corpo: ReactNode
  if (erro || !pedido) {
    corpo = <p role="alert" className="text-sm text-perigo-700">{ERROS[erro || 'pedido'] ?? ERROS.pedido}</p>
  } else if (q.isLoading) {
    corpo = <p className="text-sm text-gray-500" role="status">Carregando o pedido…</p>
  } else if (q.isError) {
    corpo = q.error.message === 'login'
      ? <p className="text-sm text-gray-700">Entre com a sua conta para continuar. <Link to={`/login?next=${encodeURIComponent(`/autorizar?pedido=${pedido}`)}`} className="text-primario-600 underline">Entrar</Link></p>
      : <p role="alert" className="text-sm text-perigo-700">{q.error.message === 'expirado' ? 'O pedido não existe mais ou expirou (vale por 10 minutos). Volte ao aplicativo e tente conectar de novo.' : 'Não foi possível carregar o pedido agora. Tente de novo em instantes.'}</p>
  } else {
    const nome = q.data?.cliente || 'Um aplicativo sem nome declarado'
    corpo = (
      <div className="space-y-4">
        <p className="text-sm text-gray-700">Um aplicativo que se apresenta como <strong>{nome}</strong> quer acessar o {SITE.nome} com a sua conta.</p>
        <p className="rounded border border-aviso-300 bg-aviso-50 px-3 py-2 text-sm text-aviso-800">O nome foi declarado pelo próprio aplicativo e o {SITE.nome} não o confere. Autorize só se foi você quem pediu a conexão agora, neste aplicativo.</p>
        {q.data?.aviso_nome && <p role="alert" className="rounded border border-aviso-300 bg-aviso-50 px-3 py-2 text-sm text-aviso-800">Atenção: o nome cita um serviço conhecido, mas o endereço de retorno não é um dos endereços fixos desse serviço. Pode ser um conector criado por outra pessoa.</p>}
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-gray-500">A resposta vai para</dt><dd className="break-all font-mono text-xs">{q.data?.host ?? 'endereço desconhecido'}</dd>
          {q.data?.registrado_em && <><dt className="text-gray-500">Registrado aqui em</dt><dd>{dataBr(q.data.registrado_em)}</dd></>}
        </dl>
        <p className="text-sm text-gray-600">Se autorizar, o aplicativo consulta os dados com o seu login, na mesma cota diária da sua conta, inclusive a de contatos. Você pode desconectar a qualquer momento no seu <Link to="/perfil" className="text-primario-600 underline">perfil</Link>.</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={enviando} onClick={() => void decidir(true)} className="rounded-md bg-primario-600 px-4 py-2 text-sm text-white hover:bg-primario-700 disabled:opacity-50">Autorizar</button>
          <button type="button" disabled={enviando} onClick={() => void decidir(false)} className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 disabled:opacity-50">Negar</button>
        </div>
        {falha && <p role="alert" className="text-sm text-perigo-700">{falha}</p>}
      </div>
    )
  }
  return (
    <div className="max-w-xl space-y-4">
      <h1 className="text-titulo-1 text-gray-900">Autorizar aplicativo</h1>
      <section className="rounded-lg border border-gray-200 bg-white p-4">{corpo}</section>
    </div>
  )
}
