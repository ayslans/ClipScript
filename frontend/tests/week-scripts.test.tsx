import { act, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test, vi } from "vitest"

import { WeekScripts } from "@/components/week-scripts"
import { useSelection } from "@/stores/selection"
import { mockApi, renderWithQuery, weekJob } from "./helpers"

afterEach(() => vi.useRealTimers())

const script = (number: number, problem: string | null = null) => ({
  key: `k${number}`,
  title: `Roteiro ${number}`,
  text: `Fala ${number}.`,
  problem,
})
const week = (count = 9, required = 7) => ({
  scripts: Array.from({ length: count }, (_, index) => script(index + 1)),
  required,
  problem: null as string | null,
  notice: null as string | null,
})

function show(read: () => object = week, reply: { status?: number; body: unknown } = { status: 202, body: [weekJob] }) {
  const api = mockApi((method, path) => {
    if (method === "POST") return reply
    return { body: path === "/api/voice" ? { ready: true, notes: [] } : read() }
  })
  renderWithQuery(<WeekScripts />)
  return api
}

const box = (number: number) => screen.findByRole("checkbox", { name: new RegExp(`Roteiro ${number}$`) })
const pick = async (...numbers: number[]) => {
  for (const number of numbers) await userEvent.click(await box(number))
}
const row = async (number: number) => within((await box(number)).closest("li")!)
const generate = (count = 7) => screen.getByRole("button", { name: `Gerar ${count} vídeos` })

test("mostra o texto exato que será falado", async () => {
  show()
  expect(await screen.findAllByRole("checkbox")).toHaveLength(9)
  await userEvent.click((await row(2)).getByText("Ler o texto"))
  expect(screen.getByText("Fala 2.")).toBeVisible()
})

test("explica o que acontece com o texto e com os vídeos atuais", async () => {
  show()
  expect(await screen.findByText(/a IA o transforma em fala.*vão para a pasta SEMANA-ANTERIOR/)).toBeVisible()
})

test("mostra o aviso da produção automática", async () => {
  show(() => ({ ...week(), notice: "Produção automática ligada." }))
  expect(await screen.findByText("Produção automática ligada.")).toBeVisible()
})

test("numera na ordem da escolha e renumera ao desmarcar", async () => {
  show()
  await pick(8, 1)
  expect((await row(8)).getByText("0")).toBeVisible()
  expect((await row(1)).getByText("1")).toBeVisible()
  expect(screen.getByText("2 de 7 escolhidos")).toBeVisible()
  await pick(8)
  expect((await row(1)).getByText("0")).toBeVisible()
})

test("libera o botão só com sete e envia uma vez, na ordem", async () => {
  const api = show()
  await pick(9, 1, 2, 3, 4, 5)
  expect(generate()).toBeDisabled()
  await pick(6)
  expect(await box(7)).toBeDisabled()
  await userEvent.dblClick(generate())
  await waitFor(() => expect(useSelection.getState().jobId).toBe(weekJob.id))
  const posts = api.mock.calls.filter(([, init]) => init?.method === "POST")
  expect(posts.map(([path, init]) => [path, init?.body])).toEqual([
    ["/api/week", JSON.stringify({ keys: ["k9", "k1", "k2", "k3", "k4", "k5", "k6"] })],
  ])
  expect(await screen.findByText("0 de 7 escolhidos")).toBeVisible()
})

test("roteiro com pendência mostra o motivo e não pode ser escolhido", async () => {
  show(() => ({ ...week(), scripts: [script(1, "Escreva por extenso: 24/7"), script(2)] }))
  expect(await box(1)).toBeDisabled()
  expect(screen.getByText("Escreva por extenso: 24/7")).toBeVisible()
})

test("recusa mostra o motivo e atualiza a lista", async () => {
  const api = show(() => week(3, 3), { status: 409, body: { detail: "O arquivo mudou." } })
  await pick(1, 2, 3)
  expect(screen.getByText("3 de 3 escolhidos")).toBeVisible()
  const reads = () => api.mock.calls.filter(([path, init]) => path === "/api/week" && !init?.method).length
  const before = reads()
  await userEvent.click(generate(3))
  expect(await screen.findByText("O arquivo mudou.")).toBeVisible()
  await waitFor(() => expect(reads()).toBeGreaterThan(before))
})

test("arquivo novo troca os roteiros e descarta a escolha antiga", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  let current = week()
  show(() => current)
  await pick(1)
  current = { ...week(), scripts: [{ ...script(20), key: "novo" }] }
  await act(() => vi.advanceTimersByTimeAsync(16_000))
  expect(await box(20)).not.toBeChecked()
  expect(screen.getByText("0 de 7 escolhidos")).toBeVisible()
})

test("problema com o arquivo aparece no lugar da lista", async () => {
  show(() => ({ scripts: [], required: 0, problem: "Coloque o arquivo na pasta.", notice: null }))
  expect(await screen.findByRole("alert")).toHaveTextContent("Coloque o arquivo na pasta.")
  expect(screen.queryByRole("button")).toBeNull()
})
