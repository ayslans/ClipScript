"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { FilmSlateIcon, SpinnerGapIcon } from "@phosphor-icons/react"
import { useForm } from "react-hook-form"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { type NewJob, newJobSchema } from "@/lib/api"
import { useCreateJob, useVoice } from "@/hooks/queries"

export function NewVideoForm() {
  const voiceMissing = useVoice().data?.ready === false
  const createJob = useCreateJob()
  const form = useForm<NewJob>({ resolver: zodResolver(newJobSchema), defaultValues: { url: "" } })
  const error = form.formState.errors.url?.message ?? createJob.error?.message

  const submit = form.handleSubmit(({ url }) => {
    if (createJob.isPending) return
    createJob.mutate(url, { onSuccess: () => form.reset() })
  })

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-3">
      <Label htmlFor="url" className="text-base">
        Link do vídeo de exemplo
      </Label>
      <div className="flex flex-col gap-3 sm:flex-row">
        <Input
          id="url"
          type="url"
          inputMode="url"
          autoComplete="off"
          placeholder="https://www.youtube.com/watch?v=..."
          aria-invalid={Boolean(error)}
          aria-describedby="url-help"
          className="h-12 bg-card px-4 text-base md:text-base"
          {...form.register("url", { onChange: () => createJob.reset() })}
        />
        <Button type="submit" className="h-12 px-5 text-base" disabled={voiceMissing || createJob.isPending}>
          {createJob.isPending ? (
            <SpinnerGapIcon className="size-5 motion-safe:animate-spin" aria-hidden />
          ) : (
            <FilmSlateIcon className="size-5" weight="fill" aria-hidden />
          )}
          Criar vídeo
        </Button>
      </div>
      <p id="url-help" className="text-sm text-muted-foreground" aria-live="polite">
        {error ? (
          <span className="font-medium text-destructive">{error}</span>
        ) : (
          "YouTube, Instagram ou TikTok, até 10 minutos. Cada vídeo usa créditos da sua conta da OpenAI."
        )}
      </p>
      {voiceMissing && (
        <p className="rounded-md bg-accent px-4 py-3 text-sm">
          Falta o perfil da sua voz. Grave de 10 a 15 segundos de fala e rode o ClipScript com{" "}
          <code className="font-semibold">--criar-voz gravacao.mp3</code>. O passo a passo está no README.
        </p>
      )}
    </form>
  )
}
