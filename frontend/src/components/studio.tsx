"use client"

import { JobDetail } from "@/components/job-detail"
import { JobList } from "@/components/job-list"
import { useJobs } from "@/hooks/queries"
import { useSelection } from "@/stores/selection"

export function Studio() {
  const { data: jobs } = useJobs()
  const chosen = useSelection((state) => state.jobId)
  // A seleção salva pode ser de um vídeo que não existe mais.
  const selected = jobs?.find((job) => job.id === chosen) ?? jobs?.[0]

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
      <JobList selectedId={selected?.id ?? null} />
      {selected && <JobDetail id={selected.id} />}
    </div>
  )
}
