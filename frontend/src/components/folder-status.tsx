"use client"

import { FolderIcon } from "@phosphor-icons/react"

import { Button } from "@/components/ui/button"
import { useSaveToFolder } from "@/hooks/queries"
import type { Job } from "@/lib/api"
import { formatDate } from "@/lib/utils"

/** Situação da cópia na pasta do Google Drive; só existe nos vídeos da semana. */
export function FolderStatus({ job }: { job: Job }) {
  const save = useSaveToFolder()
  if (!job.folder) return null

  return (
    <div className="flex flex-col items-start gap-3 text-sm" aria-live="polite">
      {job.folder.saved_at ? (
        <p>
          Salvo na pasta como SEMANANEW{job.slot}.mp4 em {formatDate(job.folder.saved_at)}
        </p>
      ) : (
        <>
          <p className="max-w-prose">{save.error?.message ?? job.folder.error}</p>
          <Button
            variant="outline"
            className="h-11 px-4"
            disabled={save.isPending}
            onClick={() => save.mutate(job.id)}
          >
            <FolderIcon weight="bold" aria-hidden />
            Salvar na pasta
          </Button>
        </>
      )}
    </div>
  )
}
