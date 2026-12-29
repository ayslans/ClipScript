import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { expect, test } from "vitest"

import { NewVideoForm } from "@/components/new-video-form"
import { useSelection } from "@/stores/selection"
import { job, mockApi, renderWithQuery } from "./helpers"

const voice = (ready: boolean) => ({ body: { ready, notes: [] } })
const field = () => screen.findByLabelText("Link do vídeo de exemplo")
const button = () => screen.getByRole("button", { name: /Criar vídeo/ })

test.each(["", "abc", "http://youtu.be/a", "https://youtube.com.evil.com/a", "https://user@youtu.be/a"])(
  "recusa o link %j sem chamar a API",
  async (url) => {
    const api = mockApi(() => voice(true))
    renderWithQuery(<NewVideoForm />)
    if (url) await userEvent.type(await field(), url)
    await userEvent.click(button())
    expect(await screen.findByText(/Use um link do YouTube, Instagram ou TikTok/)).toBeVisible()
    expect(await field()).toHaveAccessibleDescription(/Use um link/)
    expect(api.mock.calls.every(([, init]) => init?.method !== "POST")).toBe(true)
  },
)

test("envia uma vez e seleciona o vídeo criado", async () => {
  const api = mockApi((method) => (method === "POST" ? { status: 202, body: job } : voice(true)))
  renderWithQuery(<NewVideoForm />)
  await userEvent.type(await field(), job.url)
  await userEvent.dblClick(button())
  await waitFor(() => expect(useSelection.getState().jobId).toBe(job.id))
  const posts = api.mock.calls.filter(([, init]) => init?.method === "POST")
  expect(posts.map(([, init]) => init?.body)).toEqual([JSON.stringify({ url: job.url })])
  expect(await field()).toHaveValue("")
})

test("mostra o motivo quando a API recusa", async () => {
  mockApi((method) => (method === "POST" ? { status: 409, body: { detail: "Defina a chave." } } : voice(true)))
  renderWithQuery(<NewVideoForm />)
  await userEvent.type(await field(), job.url)
  await userEvent.click(button())
  expect(await screen.findByText("Defina a chave.")).toBeVisible()
})

test("sem perfil de voz, explica como criar", async () => {
  mockApi(() => voice(false))
  renderWithQuery(<NewVideoForm />)
  expect(await screen.findByText(/--criar-voz/)).toBeVisible()
  expect(button()).toBeDisabled()
})
