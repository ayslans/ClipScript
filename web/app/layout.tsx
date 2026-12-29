import type { Metadata } from "next"
import { Bricolage_Grotesque } from "next/font/google"
import type { ReactNode } from "react"

import { Providers } from "@/components/providers"
import "./globals.css"

const bricolage = Bricolage_Grotesque({ variable: "--font-bricolage", subsets: ["latin"] })

export const metadata: Metadata = {
  title: "ClipScript",
  description: "Crie vídeos narrados com a sua voz a partir de um link.",
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR" className={bricolage.variable}>
      <body className="min-h-dvh antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}
