import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import {
  createJob,
  createWeek,
  getJob,
  getVoice,
  getWeek,
  isActive,
  type Job,
  listJobs,
  retryWeekly,
  saveToFolder,
} from "@/lib/api"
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

export const useWeek = () => useQuery({ queryKey: ["week"], queryFn: getWeek, refetchInterval: IDLE_POLL_MS })

export function useCreateWeek() {
  const client = useQueryClient()
  const select = useSelection((state) => state.select)
  return useMutation({
    mutationFn: createWeek,
    onSuccess: ([first]) => {
      select(first.id)
      return client.invalidateQueries({ queryKey: ["jobs"] })
    },
    // Pode ter falhado porque o arquivo mudou.
    onError: () => client.invalidateQueries({ queryKey: ["week"] }),
  })
}

export function useSaveToFolder() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: saveToFolder,
    onSuccess: () => client.invalidateQueries({ queryKey: ["jobs"] }),
  })
}

export const useCreateJob = () => useStartJob(createJob)
export const useRetryJob = () => useStartJob((job: Job) => (job.url ? createJob(job.url) : retryWeekly(job.id)))

function useStartJob<T>(mutationFn: (input: T) => Promise<Job>) {
  const client = useQueryClient()
  const select = useSelection((state) => state.select)
  return useMutation({
    mutationFn,
    onSuccess: (job) => {
      select(job.id)
      return client.invalidateQueries({ queryKey: ["jobs"] })
    },
  })
}
