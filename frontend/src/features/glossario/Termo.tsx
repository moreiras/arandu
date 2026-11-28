// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { ReactNode } from 'react'
import { Link } from '../../components/layout/LinkDatado'
import { verbetePorId } from './busca'

/**
 * Link de um termo para o verbete do glossário (`<Termo id="rov">ROV</Termo>`). A definição vai no `title` para quem passa o mouse; o
 * destino é a âncora estável do verbete. Id inexistente rende só o texto, sem link quebrado.
 */
export function Termo({ id, children }: { id: string; children?: ReactNode }) {
  const v = verbetePorId(id)
  if (!v) return <>{children}</>
  return (
    <Link to={`/glossario#${v.id}`} title={v.definicao} className="underline decoration-dotted underline-offset-2 hover:text-primario-700">
      {children ?? v.termo}
    </Link>
  )
}
