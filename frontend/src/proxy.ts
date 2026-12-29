import { createHmac } from "node:crypto"
import { type NextRequest, NextResponse } from "next/server"

export const config = { matcher: "/api/:path*" }

const LOCAL_HOST = /^(localhost|127\.0\.0\.1)(:\d+)?$/

const encode = (value: object) => Buffer.from(JSON.stringify(value)).toString("base64url")

/** Assina cada pedido da página à API; o segredo e o token ficam no servidor. */
export function proxy(request: NextRequest) {
  // Outro site pode apontar o próprio domínio para esta máquina e usar a assinatura da página.
  if (!LOCAL_HOST.test(request.headers.get("host") ?? "")) {
    return NextResponse.json({ detail: "Abra a página em http://localhost:3000." }, { status: 403 })
  }
  const secret = process.env.API_JWT_SECRET
  if (!secret) {
    console.error("Defina API_JWT_SECRET em backend/.env.jwt.")
    return NextResponse.json({ detail: "A página não está configurada. Veja o log do servidor." }, { status: 500 })
  }
  const now = Math.floor(Date.now() / 1000)
  const content = `${encode({ alg: "HS256", typ: "JWT" })}.${encode({ sub: "web", iat: now, exp: now + 60 })}`
  const signature = createHmac("sha256", secret).update(content).digest("base64url")
  const headers = new Headers(request.headers)
  headers.set("authorization", `Bearer ${content}.${signature}`)
  return NextResponse.next({ request: { headers } })
}
