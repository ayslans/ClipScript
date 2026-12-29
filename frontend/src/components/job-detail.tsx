"use client"

import { ArrowClockwiseIcon, DownloadSimpleIcon } from "@phosphor-icons/react"

import { Button, buttonVariants } from "@/components/ui/button"
import { shortLink, videoUrl } from "@/lib/api"
import { useCreateJob, useJob } from "@/hooks/queries"

// Ordem dos nós do grafo em automator-agent/agent_graph.py.
const STEPS = [
  ["download", "Baixando o áudio do exemplo"],
  ["ingest", "Conferindo o arquivo"],
  ["preprocess_audio", "Limpando o áudio"],
  ["transcribe", "Ouvindo o exemplo"],
  ["write_script", "Escrevendo o roteiro"],
  ["narrate", "Narrando com a sua voz"],
  ["plan_scenes", "Escolhendo as cenas"],
  ["render", "Montando o vídeo"],
]

export function JobDetail({ id }: { id: string }) {
  const { data: job } = useJob(id)
  const retry = useCreateJob()
  if (!job) return null

  const stepIndex = STEPS.findIndex(([name]) => name === job.step)
  return (
    <section aria-label="Vídeo selecionado" className="flex min-w-0 flex-col gap-5 rounded-xl bg-card p-5 sm:p-8">
      <a
        href={job.url}
        target="_blank"
        rel="noreferrer"
        className="w-fit max-w-full truncate text-sm text-muted-foreground underline underline-offset-4"
      >
        Exemplo: {shortLink(job.url)}
      </a>

      {job.status === "queued" && <p className="text-2xl font-semibold">Na fila, aguardando o vídeo anterior</p>}

      {job.status === "running" && (
        <div className="flex flex-col gap-4">
          <p className="text-2xl font-semibold" aria-live="polite">
            {STEPS[stepIndex]?.[1] ?? "Começando"}
          </p>
          <progress
            value={stepIndex + 1}
            max={STEPS.length}
            aria-label="Etapas do vídeo"
            className="h-2 w-full overflow-hidden rounded-full accent-primary"
          />
          <p className="text-sm text-muted-foreground">
            Etapa {stepIndex + 1} de {STEPS.length}. Leva alguns minutos, e você pode fechar esta página.
          </p>
        </div>
      )}

      {job.status === "failed" && (
        <div className="flex flex-col items-start gap-4">
          <p className="text-2xl font-semibold">O vídeo não foi criado</p>
          <p className="max-w-prose whitespace-pre-line break-words">{job.error}</p>
          <Button className="h-11 px-4" disabled={retry.isPending} onClick={() => retry.mutate(job.url)}>
            <ArrowClockwiseIcon weight="bold" aria-hidden />
            Tentar de novo
          </Button>
          <p className="text-sm text-muted-foreground">Tentar de novo escreve outro roteiro e usa créditos da OpenAI.</p>
          {job.script && (
            <div>
              <h2 className="font-semibold">Roteiro já escrito</h2>
              <p className="mt-2 max-w-prose leading-relaxed">{job.script}</p>
            </div>
          )}
          {retry.error && <p className="text-sm font-medium text-destructive">{retry.error.message}</p>}
        </div>
      )}

      {job.status === "completed" && (
        <div className="grid gap-6 md:grid-cols-[minmax(0,18rem)_minmax(0,1fr)] md:gap-8">
          <video
            key={job.id}
            aria-label="Vídeo gerado"
            src={videoUrl(job.id)}
            controls
            playsInline
            preload="metadata"
            className="aspect-9/16 w-full rounded-lg bg-foreground"
          />
          <div className="flex flex-col items-start gap-5">
            <h2 className="text-xl font-semibold">Roteiro</h2>
            <p className="max-w-prose text-lg leading-relaxed">{job.script}</p>
            <a className={buttonVariants({ className: "h-11 px-4" })} href={`${videoUrl(job.id)}?download=1`}>
              <DownloadSimpleIcon weight="bold" aria-hidden />
              Baixar vídeo
            </a>
          </div>
        </div>
      )}
    </section>
  )
}
