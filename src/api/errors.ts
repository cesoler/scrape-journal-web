import type { Source } from './types'

export class ApiError extends Error {
  readonly code: string
  readonly sources: Source[]

  constructor(code: string, message: string, sources: Source[] = []) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.sources = sources
  }
}
