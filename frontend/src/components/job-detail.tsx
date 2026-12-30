"use client"

import { ArrowClockwiseIcon, DownloadSimpleIcon } from "@phosphor-icons/react"

import { Button, buttonVariants } from "@/components/ui/button"
import { FolderStatus } from "@/components/folder-status"
import { sourceLabel, videoUrl } from "@/lib/api"
import { useJob, useRetryJob } from "@/hooks/queries"

// Ordem dos nós do grafo em backend/app/agent/graph.py.
const LINK_STEPS = [
  ["download", "Baixando o áudio do exemplo"],
  ["ingest", "Conferindo o arquivo"],
  ["preprocess_audio", "Limpando o áudio"],
  ["transcribe", "Ouvindo o exemplo"],
  ["write_script", "Escrevendo o roteiro"],
  ["narrate", "Narrando com a sua voz"],
  ["direct_sound", "Dando emoção à voz"],
  ["plan_animation", "Escolhendo as cenas"],
  ["animate", "Desenhando e animando"],
]
// O roteiro da semana já vem pronto: só vira fala e começa na narração.
const WEEK_STEPS = [["prepare_speech", "Preparando a fala"], ...LINK_STEPS.slice(5)]

export function JobDetail({ id }: { id: string }) {
  const { data: job } = useJob(id)
  const retry = useRetryJob()
  if (!job) return null

  const steps = job.url ? LINK_STEPS : WEEK_STEPS
  const stepIndex = steps.findIndex(([name]) => name === job.step)
  return (
    <section aria-label="Vídeo selecionado" className="flex min-w-0 flex-col gap-5 rounded-xl bg-card p-5 sm:p-8">
      {job.url ? (
        <a
          href={job.url}
          target="_blank"
          rel="noreferrer"
          className="w-fit max-w-full truncate text-sm text-muted-foreground underline underline-offset-4"
        >
          Exemplo: {sourceLabel(job)}
        </a>
      ) : (
        <p className="text-sm text-muted-foreground">{sourceLabel(job)}</p>
      )}

      {job.status === "queued" && <p className="text-2xl font-semibold">Na fila, aguardando o vídeo anterior</p>}

      {job.status === "running" && (
        <div className="flex flex-col gap-4">
          <p className="text-2xl font-semibold" aria-live="polite">
            {steps[stepIndex]?.[1] ?? "Começando"}
          </p>
          <progress
            value={stepIndex + 1}
            max={steps.length}
            aria-label="Etapas do vídeo"
            className="h-2 w-full overflow-hidden rounded-full accent-primary"
          />
          <p className="text-sm text-muted-foreground">
            {stepIndex >= 0 && `Etapa ${stepIndex + 1} de ${steps.length}. `}Leva alguns minutos, e você pode fechar esta página.
          </p>
        </div>
      )}

      {job.status === "failed" && (
        <div className="flex flex-col items-start gap-4">
          <p className="text-2xl font-semibold">O vídeo não foi criado</p>
          <p className="max-w-prose whitespace-pre-line break-words">{job.error}</p>
          <Button className="h-11 px-4" disabled={retry.isPending} onClick={() => retry.mutate(job)}>
            <ArrowClockwiseIcon weight="bold" aria-hidden />
            Tentar de novo
          </Button>
          <p className="text-sm text-muted-foreground">
            {job.url
              ? "Tentar de novo escreve outro roteiro e usa créditos da OpenAI."
              : "Refaz só este vídeo, com o mesmo texto. As cenas usam créditos da OpenAI."}
          </p>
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
            {job.rewritten && (
              <p className="max-w-prose font-medium">Parte desta fala foi escrita pela IA. Confira antes de postar.</p>
            )}
            {job.credit && (
              <p className="max-w-prose">
                Ao publicar, inclua na descrição: <strong className="select-all">{job.credit}</strong>
              </p>
            )}
            {job.without_music && (
              <p className="max-w-prose">Este vídeo saiu sem música porque o Coverr não respondeu.</p>
            )}
            <a className={buttonVariants({ className: "h-11 px-4" })} href={`${videoUrl(job.id)}?download=1`}>
              <DownloadSimpleIcon weight="bold" aria-hidden />
              Baixar vídeo
            </a>
            <FolderStatus job={job} />
          </div>
        </div>
      )}
    </section>
  )
}
