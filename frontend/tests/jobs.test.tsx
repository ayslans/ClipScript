import { act, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test, vi } from "vitest"

import { JobDetail } from "@/components/job-detail"
import { JobList } from "@/components/job-list"
import { job, mockApi, renderWithQuery, weekJob } from "./helpers"

afterEach(() => vi.useRealTimers())

const detail = (changes: object) => mockApi(() => ({ body: { ...job, script: null, rewritten: false, credit: null, without_music: false, ...changes } }))

test("mostra a etapa em linguagem simples", async () => {
  detail({})
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Narrando com a sua voz")).toBeVisible()
  expect(screen.getByRole("progressbar")).toHaveAttribute("value", "6")
})

test("espera antes da primeira etapa não parece erro", async () => {
  detail({ step: null })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Começando")).toBeVisible()
  expect(screen.getByText(/você pode fechar esta página/)).toBeVisible()
  expect(screen.queryByText(/Etapa 0/)).toBeNull()
})

test("mostra a animação como última etapa", async () => {
  detail({ step: "animate" })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Desenhando e animando")).toBeVisible()
  expect(screen.getByText(/Etapa 9 de 9/)).toBeVisible()
})

test("vídeo pronto tem player, roteiro e download", async () => {
  detail({ status: "completed", step: null, script: "Meu roteiro." })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Meu roteiro.")).toBeVisible()
  expect(screen.getByLabelText("Vídeo gerado")).toHaveAttribute("src", `/api/jobs/${job.id}/video`)
  expect(screen.getByRole("link", { name: /Baixar vídeo/ })).toHaveAttribute(
    "href",
    `/api/jobs/${job.id}/video?download=1`,
  )
})

test("vídeo com música do Coverr mostra o crédito a publicar", async () => {
  detail({ status: "completed", step: null, script: "Oi.", credit: "Videos by Coverr (coverr.co)" })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Videos by Coverr (coverr.co)")).toBeVisible()
  expect(screen.getByText(/inclua na descrição/)).toBeVisible()
  expect(screen.queryByText(/sem música/)).toBeNull()
})

test("fala escrita pela IA pede conferência", async () => {
  detail({ status: "completed", step: null, script: "Oi.", rewritten: true })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Parte desta fala foi escrita pela IA. Confira antes de postar.")).toBeVisible()
})

test("vídeo sem música explica o motivo", async () => {
  detail({ status: "completed", step: null, script: "Oi.", without_music: true })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Este vídeo saiu sem música porque o Coverr não respondeu.")).toBeVisible()
})

test("lista parada também percebe que a API caiu", async () => {
  vi.useFakeTimers()
  let online = true
  mockApi(() => (online ? { body: [{ ...job, status: "completed" }] } : "offline"))
  renderWithQuery(<JobList selectedId={null} />)
  await act(() => vi.advanceTimersByTimeAsync(100))
  online = false
  await act(() => vi.advanceTimersByTimeAsync(16_000))
  expect(screen.getByRole("alert")).toHaveTextContent("Sem conexão")
})

test("falha mostra o motivo, o roteiro já pago e o custo de repetir", async () => {
  detail({ status: "failed", script: "Meu roteiro.", error: "O vídeo de exemplo passa de 10 minutos." })
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("O vídeo de exemplo passa de 10 minutos.")).toBeVisible()
  expect(screen.getByRole("button", { name: /Tentar de novo/ })).toBeEnabled()
  expect(screen.getByText("Meu roteiro.")).toBeVisible()
  expect(screen.getByText(/usa créditos/)).toBeVisible()
})

test("lista avisa quando a API cai e se recupera sozinha", async () => {
  vi.useFakeTimers()
  let online = false
  mockApi(() => (online ? { body: [job] } : "offline"))
  renderWithQuery(<JobList selectedId={null} />)
  await act(() => vi.advanceTimersByTimeAsync(100))
  expect(screen.getByText("Sem conexão com o servidor. Tentando de novo...")).toBeVisible()
  online = true
  await act(() => vi.advanceTimersByTimeAsync(2500))
  expect(screen.queryByText(/Sem conexão/)).toBeNull()
  expect(screen.getByText("youtube.com/shorts/abc")).toBeVisible()
})

test("lista vazia orienta o primeiro passo", async () => {
  mockApi(() => ({ body: [] }))
  renderWithQuery(<JobList selectedId={null} />)
  expect(await screen.findByText(/Nenhum vídeo ainda/)).toBeVisible()
})

test("vídeo da semana mostra nome e título, com as próprias etapas", async () => {
  detail(weekJob)
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("SEMANANEW0: Roteiro oito")).toBeVisible()
  expect(screen.queryByRole("link", { name: /Roteiro oito/ })).toBeNull()
  expect(screen.getByText(/Etapa 2 de 5/)).toBeVisible()
})

test("vídeo por link segue com nove etapas", async () => {
  detail({})
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText(/Etapa 6 de 9/)).toBeVisible()
})

test("tentar de novo um vídeo da semana refaz só aquele número", async () => {
  const api = detail({ ...weekJob, slot: 3, status: "failed", error: "Falhou." })
  renderWithQuery(<JobDetail id={job.id} />)
  await userEvent.click(await screen.findByRole("button", { name: /Tentar de novo/ }))
  const writes = api.mock.calls.filter(([, init]) => init?.method)
  expect(writes.map(([path, init]) => [init?.method, path])).toEqual([["PUT", `/api/jobs/${job.id}/retry`]])
  expect(screen.getByText(/Refaz só este vídeo, com o mesmo texto/)).toBeVisible()
  expect(screen.queryByText(/outro roteiro/)).toBeNull()
})

test("lista mostra o nome do vídeo da semana", async () => {
  mockApi(() => ({ body: [weekJob] }))
  renderWithQuery(<JobList selectedId={null} />)
  expect(await screen.findByText("SEMANANEW0: Roteiro oito")).toBeVisible()
})
