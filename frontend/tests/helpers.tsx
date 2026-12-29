import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { render } from "@testing-library/react"
import type { ReactElement } from "react"
import { vi } from "vitest"

import type { Job } from "@/lib/api"

export const LINK = "https://www.youtube.com/shorts/abc"

export const job: Job = {
  id: "ab12cd34",
  url: LINK,
  status: "running",
  step: "narrate",
  error: null,
  created_at: "2026-12-29T12:00:00Z",
  title: null,
  batch: null,
  slot: null,
  folder: null,
}

export const weekJob: Job = { ...job, url: null, title: "Roteiro oito", batch: "b1", slot: 0 }

export function renderWithQuery(ui: ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>)
}

type Reply = { status?: number; body: unknown } | "offline"

/** Responde a cada rota da API; a função é consultada em toda chamada. */
export function mockApi(reply: (method: string, path: string) => Reply) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const result = reply(init?.method ?? "GET", path)
    if (result === "offline") throw new TypeError("fetch failed")
    return new Response(JSON.stringify(result.body), { status: result.status ?? 200 })
  })
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}
