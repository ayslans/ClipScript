import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, test } from "vitest"

import { JobDetail } from "@/components/job-detail"
import { job, mockApi, renderWithQuery, weekJob } from "./helpers"

const show = (changes: object) => {
  const api = mockApi(() => ({ body: { ...weekJob, status: "completed", step: null, script: "Oi.", rewritten: false, credit: null, without_music: false, ...changes } }))
  renderWithQuery(<JobDetail id={job.id} />)
  return api
}

test("mostra com que nome e quando foi salvo", async () => {
  const saved_at = "2026-12-29T12:00:00Z"
  show({ slot: 3, folder: { saved_at, error: null } })
  const status = await screen.findByText(/Salvo na pasta como SEMANANEW3\.mp4/)
  expect(status).toHaveTextContent(new Date(saved_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }))
  expect(screen.queryByRole("button", { name: "Salvar na pasta" })).toBeNull()
})

test("pasta indisponível mostra o motivo e salva a pedido", async () => {
  const api = show({ folder: { saved_at: null, error: "A pasta não está disponível." } })
  expect(await screen.findByText("A pasta não está disponível.")).toBeVisible()
  expect(screen.getByRole("link", { name: /Baixar vídeo/ })).toBeVisible()
  await userEvent.click(screen.getByRole("button", { name: "Salvar na pasta" }))
  const writes = api.mock.calls.filter(([, init]) => init?.method)
  expect(writes.map(([path, init]) => [init?.method, path])).toEqual([["PUT", "/api/jobs/ab12cd34/folder"]])
})

test("vídeo por link não fala da pasta", async () => {
  show({ ...job, status: "completed", folder: null })
  expect(await screen.findByRole("link", { name: /Baixar vídeo/ })).toBeVisible()
  expect(screen.queryByText(/pasta/)).toBeNull()
})
