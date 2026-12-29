"use client"

import { CheckCircleIcon, ClockIcon, type Icon, WarningCircleIcon, WaveformIcon } from "@phosphor-icons/react"

import { Badge } from "@/components/ui/badge"
import { type Job, shortLink } from "@/lib/api"
import { useJobs } from "@/hooks/queries"
import { useSelection } from "@/stores/selection"
import { cn } from "@/lib/utils"

const STATUS: Record<Job["status"], { label: string; icon: Icon; className: string }> = {
  queued: { label: "Na fila", icon: ClockIcon, className: "bg-secondary text-secondary-foreground" },
  running: { label: "Criando", icon: WaveformIcon, className: "bg-primary text-primary-foreground" },
  completed: { label: "Pronto", icon: CheckCircleIcon, className: "bg-success text-white" },
  failed: { label: "Falhou", icon: WarningCircleIcon, className: "bg-destructive text-white" },
}

const formatDate = (value: string) =>
  new Date(value).toLocaleString("pt-BR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })

export function JobList({ selectedId }: { selectedId: string | null }) {
  const { data: jobs, isError } = useJobs()
  const select = useSelection((state) => state.select)

  return (
    <section aria-labelledby="jobs-title" className="flex min-w-0 flex-col gap-4">
      <h2 id="jobs-title" className="text-xl font-semibold">
        Seus vídeos
      </h2>
      {isError && (
        <p role="alert" className="rounded-md bg-accent px-4 py-3 text-sm">
          Sem conexão com o servidor. Tentando de novo...
        </p>
      )}
      {jobs?.length === 0 && (
        <p className="text-muted-foreground">Nenhum vídeo ainda. Cole um link acima para criar o primeiro.</p>
      )}
      <ul className="flex flex-col">
        {jobs?.map((job) => {
          const { label, icon: StatusIcon, className } = STATUS[job.status]
          const selected = job.id === selectedId
          return (
            <li key={job.id}>
              <button
                type="button"
                aria-current={selected || undefined}
                onClick={() => select(job.id)}
                className={cn(
                  "flex w-full items-center gap-3 rounded-md px-3 py-3 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring",
                  selected ? "bg-card" : "hover:bg-card/50",
                )}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{shortLink(job.url)}</span>
                  <span className="text-sm text-muted-foreground">{formatDate(job.created_at)}</span>
                </span>
                <Badge className={cn("h-6", className)}>
                  <StatusIcon weight="bold" aria-hidden />
                  {label}
                </Badge>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
