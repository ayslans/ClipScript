import { act, screen } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"

import { JobDetail } from "@/components/job-detail"
import { JobList } from "@/components/job-list"
import { job, mockApi, renderWithQuery } from "./helpers"

afterEach(() => vi.useRealTimers())

const detail = (changes: object) => mockApi(() => ({ body: { ...job, script: null, ...changes } }))

test("mostra a etapa em linguagem simples", async () => {
  detail({})
  renderWithQuery(<JobDetail id={job.id} />)
  expect(await screen.findByText("Narrando com a sua voz")).toBeVisible()
  expect(screen.getByRole("progressbar")).toHaveAttribute("value", "6")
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
