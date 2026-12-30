import { z } from "zod"

// Mesma lista de ALLOWED_HOSTS em backend/app/agent/tools/download.py.
const ALLOWED_HOSTS = [
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "youtu.be",
  "instagram.com",
  "www.instagram.com",
  "tiktok.com",
  "www.tiktok.com",
  "vm.tiktok.com",
]

function isVideoLink(value: string) {
  if (!URL.canParse(value)) return false
  const { protocol, host, username } = new URL(value)
  return protocol === "https:" && !username && ALLOWED_HOSTS.includes(host)
}

export const newJobSchema = z.object({
  url: z
    .string()
    .trim()
    .refine(isVideoLink, "Use um link do YouTube, Instagram ou TikTok, começando com https://"),
})

export const jobSchema = z.object({
  id: z.string(),
  url: z.string().nullable(),
  // Só nos vídeos da semana.
  title: z.string().nullable(),
  batch: z.string().nullable(),
  slot: z.number().nullable(),
  folder: z.object({ saved_at: z.string().nullable(), error: z.string().nullable() }).nullable(),
  status: z.enum(["queued", "running", "completed", "failed"]),
  step: z.string().nullable(),
  error: z.string().nullable(),
  created_at: z.string(),
})

export const jobDetailSchema = jobSchema.extend({
  script: z.string().nullable(),
  // A IA escreveu parte da fala.
  rewritten: z.boolean(),
  credit: z.string().nullable(),
  without_music: z.boolean(),
})

const noteSchema = z.object({
  word: z.string(),
  start: z.number(),
  end: z.number(),
  note: z.string().nullable(),
  midi: z.number().nullable(),
  loudness_db: z.number(),
})

export const voiceSchema = z.object({ ready: z.boolean(), notes: z.array(noteSchema) })

export const weekSchema = z.object({
  scripts: z.array(
    z.object({ key: z.string(), title: z.string(), text: z.string(), problem: z.string().nullable() }),
  ),
  required: z.number(),
  problem: z.string().nullable(),
  notice: z.string().nullable(),
})

export type NewJob = z.infer<typeof newJobSchema>
export type Job = z.infer<typeof jobSchema>
export type Note = z.infer<typeof noteSchema>

const errorSchema = z.object({ detail: z.string() })

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init).catch(() => null)
  const body = await response?.json().catch(() => null)
  if (response?.ok) return schema.parse(body)
  const error = errorSchema.safeParse(body)
  throw new Error(error.success ? error.data.detail : "Sem conexão com o servidor. Tente de novo em instantes.")
}

export const getVoice = () => request("/voice", voiceSchema)
export const listJobs = () => request("/jobs", z.array(jobSchema))
export const getJob = (id: string) => request(`/jobs/${id}`, jobDetailSchema)
export const createJob = (url: string) =>
  request("/jobs", jobSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  })
export const getWeek = () => request("/week", weekSchema)
export const createWeek = (keys: string[]) =>
  request("/week", z.array(jobSchema), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ keys }),
  })
export const retryWeekly = (id: string) => request(`/jobs/${id}/retry`, jobSchema, { method: "PUT" })
export const saveToFolder = (id: string) => request(`/jobs/${id}/folder`, jobSchema, { method: "PUT" })

export const isActive = (job: Pick<Job, "status">) => job.status === "queued" || job.status === "running"
export const videoUrl = (id: string) => `/api/jobs/${id}/video`
export const shortLink = (url: string) => url.replace(/^https:\/\/(www\.|m\.)?/, "")
export const sourceLabel = (job: Job) => (job.url ? shortLink(job.url) : `SEMANANEW${job.slot}: ${job.title}`)
