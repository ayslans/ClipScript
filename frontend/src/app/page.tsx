import { NewVideoForm } from "@/components/new-video-form"
import { Studio } from "@/components/studio"
import { VoiceScore } from "@/components/voice-score"
import { WeekScripts } from "@/components/week-scripts"

export default function Home() {
  return (
    <main className="pb-20">
      <header className="mx-auto max-w-6xl px-5 pt-8 sm:px-8">
        <p className="text-lg font-bold">ClipScript</p>
        <h1 className="mt-8 max-w-[18ch] text-4xl leading-[1.05] font-bold tracking-tight text-balance sm:text-6xl">
          Escolha os roteiros e ouça a semana na sua voz
        </h1>
      </header>
      <VoiceScore />
      <div className="mx-auto mt-8 flex max-w-6xl flex-col gap-14 px-5 sm:px-8">
        <WeekScripts />
        <div className="max-w-3xl">
          <NewVideoForm />
        </div>
        <Studio />
      </div>
    </main>
  )
}
