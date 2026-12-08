import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, ask } from '../api/client'
import type { AskResponse, Source } from '../api/types'

export type AskState =
  | { phase: 'idle' }
  | { phase: 'loading'; question: string }
  | { phase: 'success'; question: string; data: AskResponse }
  | { phase: 'error'; question: string; message: string; sources: Source[] }

export function useAsk() {
  const [state, setState] = useState<AskState>({ phase: 'idle' })
  const controllerRef = useRef<AbortController | null>(null)

  useEffect(() => () => controllerRef.current?.abort(), [])

  const submit = useCallback(async (question: string) => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller

    setState({ phase: 'loading', question })
    try {
      const data = await ask({ question, top_k: 5 }, controller.signal)
      if (controller.signal.aborted) return
      setState({ phase: 'success', question, data })
    } catch (err) {
      if (controller.signal.aborted) return
      const message =
        err instanceof ApiError
          ? err.message
          : 'Algo deu errado ao consultar o acervo. Tente novamente em instantes.'
      setState({ phase: 'error', question, message, sources: err instanceof ApiError ? err.sources : [] })
    }
  }, [])

  return { state, submit }
}
