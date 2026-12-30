"use client"

import { FilmSlateIcon, SpinnerGapIcon } from "@phosphor-icons/react"
import { useState } from "react"

import { Button } from "@/components/ui/button"
import { useCreateWeek, useVoice, useWeek } from "@/hooks/queries"

export function WeekScripts() {
  const { data: week, error } = useWeek()
  const voiceMissing = useVoice().data?.ready === false
  const create = useCreateWeek()
  const [picked, setPicked] = useState<string[]>([])

  const problem = error?.message ?? week?.problem
  const required = week?.required ?? 0
  // O arquivo pode ter mudado depois da escolha.
  const chosen = picked.filter((key) => week?.scripts.some((script) => script.key === key && !script.problem))
  const isFull = chosen.length >= required

  const toggle = (key: string) => {
    create.reset()
    setPicked(chosen.includes(key) ? chosen.filter((other) => other !== key) : [...chosen, key])
  }
  const generate = () => {
    if (create.isPending) return
    create.mutate(chosen, { onSuccess: () => setPicked([]) })
  }

  return (
    <section aria-labelledby="week-title" className="flex max-w-3xl flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="week-title" className="text-xl font-semibold">
          Roteiros da semana
        </h2>
        {required > 0 && !problem && (
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {chosen.length} de {required} escolhidos
          </p>
        )}
      </div>

      {problem && (
        <p role="alert" className="rounded-md bg-accent px-4 py-3 text-sm">
          {problem}
        </p>
      )}

      <div aria-live="polite">
        {week?.notice && !problem && <p className="rounded-md bg-accent px-4 py-3 text-sm">{week.notice}</p>}
      </div>

      {week && !problem && (
        <>
          <ul className="flex flex-col divide-y divide-border rounded-xl bg-card px-4 sm:px-6">
            {week.scripts.map(({ key, title, text, problem: pending }) => {
              const order = chosen.indexOf(key)
              const checked = order >= 0
              return (
                <li key={key} className="flex flex-col gap-2 py-4">
                  <label className="flex items-start gap-3 font-medium has-disabled:text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={Boolean(pending) || (isFull && !checked)}
                      onChange={() => toggle(key)}
                      className="mt-1 size-5 shrink-0 accent-primary"
                    />
                    <span className="min-w-0 break-words">{title}</span>
                  </label>
                  <div className="flex flex-col gap-1 pl-8 text-sm">
                    {checked && (
                      <p className="text-muted-foreground">
                        Vídeo <span className="font-semibold text-foreground">{order}</span>
                      </p>
                    )}
                    {pending && <p className="font-medium text-destructive">{pending}</p>}
                    {text && (
                      <details>
                        <summary className="w-fit cursor-pointer underline underline-offset-4">Ler o texto</summary>
                        <p className="mt-2 max-w-prose leading-relaxed">{text}</p>
                      </details>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
          <Button
            className="h-12 w-fit px-5 text-base"
            disabled={voiceMissing || create.isPending || required === 0 || chosen.length !== required}
            onClick={generate}
          >
            {create.isPending ? (
              <SpinnerGapIcon className="size-5 motion-safe:animate-spin" aria-hidden />
            ) : (
              <FilmSlateIcon className="size-5" weight="fill" aria-hidden />
            )}
            Gerar {required} vídeos
          </Button>
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {create.error ? (
              <span className="font-medium text-destructive">{create.error.message}</span>
            ) : (
              "Texto pronto é falado como está. Se o Desenvolvimento for uma orientação de produção, a IA o transforma em fala. Os vídeos atuais vão para a pasta SEMANA-ANTERIOR, e a geração usa créditos da sua conta da OpenAI."
            )}
          </p>
        </>
      )}
    </section>
  )
}
