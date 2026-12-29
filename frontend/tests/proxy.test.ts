// @vitest-environment node
import { createHmac } from "node:crypto"
import { NextRequest } from "next/server"
import { afterEach, expect, test, vi } from "vitest"

import { proxy } from "@/proxy"

const SECRET = "segredo-de-teste-com-32-caracteres"
const send = (headers?: Record<string, string>) => proxy(new NextRequest("http://localhost:3000/api/jobs", { headers: { host: "localhost:3000", ...headers } }))
const forwarded = (response: Response) => response.headers.get("x-middleware-request-authorization") ?? ""

afterEach(() => vi.unstubAllEnvs())

test("assina o pedido por 60 segundos e ignora o que veio do navegador", () => {
  vi.stubEnv("API_JWT_SECRET", SECRET)
  const response = send({ authorization: "Bearer falso" })
  const [scheme, token] = forwarded(response).split(" ")
  const [header, payload, signature] = token.split(".")
  const decode = (part: string) => JSON.parse(Buffer.from(part, "base64url").toString())
  expect(scheme).toBe("Bearer")
  expect(signature).toBe(createHmac("sha256", SECRET).update(`${header}.${payload}`).digest("base64url"))
  expect(decode(header)).toEqual({ alg: "HS256", typ: "JWT" })
  expect(decode(payload).sub).toBe("web")
  expect(Math.abs(decode(payload).exp - Date.now() / 1000 - 60)).toBeLessThan(5)
  expect(response.headers.get("authorization")).toBeNull()
})

test("recusa pedidos feitos por outro endereço", () => {
  vi.stubEnv("API_JWT_SECRET", SECRET)
  const response = send({ host: "outro.site:3000" })
  expect(response.status).toBe(403)
  expect(forwarded(response)).toBe("")
  for (const host of ["localhost:3000", "127.0.0.1:3000"]) expect(forwarded(send({ host }))).toMatch(/^Bearer /)
})

test("sem o segredo, recusa sem explicar o motivo ao navegador", async () => {
  vi.stubEnv("API_JWT_SECRET", "")
  vi.spyOn(console, "error").mockImplementation(() => {})
  const response = send()
  expect(response.status).toBe(500)
  expect(await response.text()).not.toContain("API_JWT_SECRET")
})
