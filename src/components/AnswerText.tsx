import type { ReactNode } from 'react'
import { Badge } from './ui/badge'
import { badgeVariants } from './ui/variants'

interface Props {
  text: string
  /** Refs existentes nas fontes (ex.: N1, N2). Citações fora dessa lista não viram link. */
  validRefs: Set<string>
}

/** Renderiza a resposta em parágrafos limpos, transformando [N1] em link para o card da fonte. */
export function AnswerText({ text, validRefs }: Props) {
  const paragraphs = text
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean)

  return (
    <div className="space-y-3">
      {paragraphs.map((paragraph, pIdx) => {
        const parts: ReactNode[] = []
        const re = /\[(N\d+)\]/g
        let last = 0
        let match: RegExpExecArray | null

        while ((match = re.exec(paragraph)) !== null) {
          if (match.index > last) parts.push(paragraph.slice(last, match.index))
          const ref = match[1]
          parts.push(
            validRefs.has(ref) ? (
              <a
                key={`${pIdx}-${match.index}`}
                href={`#fonte-${ref}`}
                className={badgeVariants({ variant: 'citation' })}
              >
                {ref}
              </a>
            ) : (
              <Badge key={`${pIdx}-${match.index}`} variant="invalid" title="Fonte não encontrada">
                {ref}
              </Badge>
            ),
          )
          last = re.lastIndex
        }
        if (last < paragraph.length) parts.push(paragraph.slice(last))

        return (
          <p key={pIdx} className="text-[1.05rem] leading-relaxed">
            {parts}
          </p>
        )
      })}
    </div>
  )
}
