import type { ReactNode } from 'react'
import { project } from '../config/project'
import { Card } from './ui/card'

const FLOW = ['Pergunta', 'Busca', 'Notícias', 'LLM', 'Resposta']

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="border-t border-line pt-4">
      <h2 className="mb-3 text-xl font-semibold">{title}</h2>
      <div className="space-y-3">{children}</div>
    </section>
  )
}

function List({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5">
      {items.map((i) => (
        <li key={i}>{i}</li>
      ))}
    </ul>
  )
}

export function AboutSections() {
  return (
    <div className="mt-12 grid gap-8">
      <Section id="problema" title="Problema">
        <p>
          Encontrar informações num acervo grande de notícias exige ler muitos textos. O assistente
          recebe uma pergunta em linguagem natural, recupera as notícias mais relacionadas e usa um
          modelo de linguagem para resumir o que elas dizem, indicando as fontes de cada afirmação.
        </p>
      </Section>

      <Section id="como-funciona" title="Como funciona">
        <ol className="flex flex-wrap items-center gap-1.5">
          {FLOW.map((step, i) => (
            <li key={step} className="flex items-center gap-1.5">
              <Card as="div" padding="sm" className="py-1 text-sm font-semibold">
                {step}
              </Card>
              {i < FLOW.length - 1 && <span className="text-muted">→</span>}
            </li>
          ))}
        </ol>
        <p>
          A pergunta é usada para buscar notícias na base. As mais relacionadas são enviadas ao LLM
          com identificadores ([N1], [N2]…). O modelo é orientado a responder somente com esses textos; confira as fontes para verificar a resposta.
        </p>
      </Section>

      <Section id="base" title="Base e técnicas">
        <List
          items={[
            'Acervo de 1.368 notícias (títulos e subtítulos) coletadas do globo.com entre 22/06/2026 e 05/10/2026: jornalismo (472), entretenimento (453) e esporte (443).',
            'Recuperação (Pessoa 1): TF-IDF Híbrido com similaridade do cosseno combinando palavras/bigramas, lemas da Unidade 3, radicais de caracteres (char_wb) e editorias extraídas da URL, preservando o texto original para o modelo.',
            'Geração (Pessoa 2): Google Gemini via API com baixa temperatura (0.2), prompt estruturado com citação obrigatória de fontes ([N1]–[N5]) e filtro de relevância mínima.',
          ]}
        />
      </Section>

      <Section id="avaliacao" title="Avaliação exploratória">
        <p>
          Comparamos duas buscas em 20 perguntas. Nas 16 que tinham resposta no acervo,
          a busca híbrida encontrou ao menos uma fonte esperada entre as cinco primeiras
          em 14 casos (87,5%); a referência simples, em 12 (75%).
        </p>
        <p className="text-sm text-muted">
          As perguntas e os julgamentos foram preparados com assistência de IA e precisam de
          conferência da equipe. O conjunto é pequeno: esse resultado não garante desempenho
          geral nem fidelidade das respostas. Os critérios, exemplos de erros e resultados
          completos estão na documentação do repositório.
        </p>
      </Section>

      <Section id="limitacoes" title="Limitações e uso">
        <List
          items={[
            'O assistente consulta apenas o acervo do projeto, que pode conter notícias antigas.',
            'Não é necessário informar chave de API. O modelo é fornecido pelo Google; as consultas dependem da disponibilidade e da cota gratuita do serviço.',
            'Sua pergunta e as notícias recuperadas são enviadas ao Google para gerar a resposta. Evite incluir dados pessoais.',
            'Acontecimentos posteriores à coleta não estão na base.',
            'O modelo é orientado a reconhecer quando os textos não permitem responder; essa avaliação pode falhar.',
            'Respostas geradas podem conter erros: confira sempre as fontes citadas.',
          ]}
        />
      </Section>

      <Section id="equipe" title="Equipe">
        <ul className="grid grid-cols-[repeat(auto-fit,minmax(180px,1fr))] gap-2">
          {project.members.map((m) => (
            <Card as="li" key={m.name} padding="sm" className="flex flex-col">
              <strong>{m.name}</strong>
              <span className="text-sm text-muted">{m.role}</span>
            </Card>
          ))}
        </ul>
        <a
          href={project.repoUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-block text-accent underline underline-offset-2"
        >
          Repositório do projeto ↗
        </a>
      </Section>
    </div>
  )
}
