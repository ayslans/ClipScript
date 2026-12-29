import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { createJob, getJob, getVoice, isActive, listJobs } from "@/lib/api"
import { useSelection } from "@/stores/selection"

const POLL_MS = 2000
// Mesmo sem vídeo em andamento, percebe quando o servidor cai.
const IDLE_POLL_MS = 15_000

export const useVoice = () =>
  useQuery({
    queryKey: ["voice"],
    queryFn: getVoice,
    refetchInterval: ({ state }) => (state.status === "error" ? POLL_MS : false),
  })

export const useJobs = () =>
  useQuery({
    queryKey: ["jobs"],
    queryFn: listJobs,
    refetchInterval: ({ state }) => (state.status === "error" || state.data?.some(isActive) ? POLL_MS : IDLE_POLL_MS),
  })

export const useJob = (id: string) =>
  useQuery({
    queryKey: ["jobs", id],
    queryFn: () => getJob(id),
    refetchInterval: ({ state }) =>
      state.status === "error" || (state.data && isActive(state.data)) ? POLL_MS : false,
  })

export function useCreateJob() {
  const client = useQueryClient()
  const select = useSelection((state) => state.select)
  return useMutation({
    mutationFn: createJob,
    onSuccess: (job) => {
      select(job.id)
      return client.invalidateQueries({ queryKey: ["jobs"] })
    },
  })
}
