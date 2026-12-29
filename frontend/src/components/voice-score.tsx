"use client"

import { useEffect, useRef } from "react"
import type { WebGLRenderer } from "three"

import type { Note } from "@/lib/api"
import { useVoice } from "@/hooks/queries"

const LOW = "#2f4b9a"
const MID = "#c2255c"
const HIGH = "#f2a900"
const UNPITCHED = "#9fb0cc"
const PAGE = "#dce6f5"
const RISE_MS = 1400

/** Uma barra por palavra: altura é a nota, largura é a duração e cor mais viva é fala mais forte. */
async function drawScore(host: HTMLElement, notes: Note[], signal: AbortSignal) {
  const THREE = await import("three")
  if (signal.aborted) return

  let renderer: WebGLRenderer
  try {
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true })
  } catch {
    return // Sem WebGL, a descrição em texto continua na tela.
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
  renderer.domElement.style.display = "block"
  host.append(renderer.domElement)

  const pitches = notes.flatMap(({ midi }) => midi ?? [])
  const lowest = Math.min(...pitches)
  const range = Math.max(...pitches) - lowest || 1
  const loudest = Math.max(...notes.map((note) => note.loudness_db))
  const start = notes[0].start
  const span = notes[notes.length - 1].end - start || 1

  const scene = new THREE.Scene()
  scene.add(new THREE.HemisphereLight("#ffffff", "#8fa6d4", 2.2))
  const sun = new THREE.DirectionalLight("#ffffff", 2)
  sun.position.set(-4, 6, 8)
  scene.add(sun)

  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0)
  const melody = new THREE.Group()
  scene.add(melody)
  const bars = notes.map((note) => {
    const level = note.midi === null ? 0 : (note.midi - lowest) / range
    const color = new THREE.Color(note.midi === null ? UNPITCHED : LOW)
    if (note.midi !== null) {
      if (level < 0.5) color.lerp(new THREE.Color(MID), level * 2)
      else color.set(MID).lerp(new THREE.Color(HIGH), level * 2 - 1)
    }
    color.lerp(new THREE.Color(PAGE), Math.min(0.45, (loudest - note.loudness_db) / 30))
    const material = new THREE.MeshStandardMaterial({ color, roughness: 0.55 })
    const bar = new THREE.Mesh(box, material)
    const width = Math.max(0.08, (note.end - note.start) * 0.86)
    bar.position.x = (note.start + note.end) / 2 - start - span / 2
    bar.scale.set(width, 0.001, 0.5)
    melody.add(bar)
    return { bar, height: note.midi === null ? 0.2 : 0.5 + level * 2.6, at: (note.start - start) / span }
  })

  // As cinco linhas da pauta, atrás das barras.
  const staff = new THREE.BufferGeometry().setFromPoints(
    [0.5, 1.15, 1.8, 2.45, 3.1].flatMap((y) => [
      new THREE.Vector3(-1, y, -0.6),
      new THREE.Vector3(1, y, -0.6),
    ]),
  )
  const staffMaterial = new THREE.LineBasicMaterial({ color: "#8ea3cc" })
  const lines = new THREE.LineSegments(staff, staffMaterial)
  scene.add(lines)

  const camera = new THREE.PerspectiveCamera(16, 1, 0.1, 400)
  const render = () => renderer.render(scene, camera)
  const resize = () => {
    const { clientWidth, clientHeight } = host
    if (!clientWidth || !clientHeight) return
    renderer.setSize(clientWidth, clientHeight)
    camera.aspect = clientWidth / clientHeight
    const halfHeight = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))
    const distance = Math.max((span * 0.54) / (halfHeight * camera.aspect), 2.1 / halfHeight)
    const visibleWidth = 2 * distance * halfHeight * camera.aspect
    // Em tela larga, a fala se estica até ocupar a mesma largura do conteúdo.
    melody.scale.x = Math.max(1, Math.min(visibleWidth * 0.9, visibleWidth * (1088 / clientWidth)) / span)
    lines.scale.x = visibleWidth
    camera.position.set(-distance * 0.08, 1.6 + distance * 0.1, distance)
    camera.lookAt(0, 1.5, 0)
    camera.updateProjectionMatrix()
    render()
  }
  const grow = (progress: number) => {
    for (const { bar, height, at } of bars) {
      const own = Math.min(1, Math.max(0, (progress - at * 0.7) / 0.3))
      bar.scale.y = Math.max(0.001, height * (1 - (1 - own) ** 3))
    }
    render()
  }

  // As barras sobem na ordem da fala, uma única vez; depois nada mais é redesenhado.
  let frame = 0
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) grow(1)
  else {
    const began = performance.now()
    const tick = (now: number) => {
      const progress = Math.min(1, Math.max(0, now - began) / RISE_MS)
      grow(progress)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
  }
  const observer = new ResizeObserver(resize)
  observer.observe(host)

  signal.addEventListener("abort", () => {
    cancelAnimationFrame(frame)
    observer.disconnect()
    box.dispose()
    bars.forEach(({ bar }) => bar.material.dispose())
    staff.dispose()
    staffMaterial.dispose()
    renderer.dispose()
    renderer.domElement.remove()
  })
}

function centralNote(notes: Note[]) {
  const pitched = notes.filter((note) => note.midi !== null).sort((a, b) => a.midi! - b.midi!)
  return pitched[Math.floor(pitched.length / 2)]?.note
}

export function VoiceScore() {
  const notes = useVoice().data?.notes
  const host = useRef<HTMLDivElement>(null)
  const hasScore = notes?.some((note) => note.midi !== null)

  useEffect(() => {
    if (!hasScore || !notes || !host.current) return
    const controller = new AbortController()
    void drawScore(host.current, notes, controller.signal)
    return () => controller.abort()
  }, [hasScore, notes])

  return (
    <figure className="flex flex-col">
      <div ref={host} aria-hidden className="h-52 overflow-hidden sm:h-72" />
      <figcaption className="mx-auto w-full max-w-6xl px-5 pt-3 text-sm text-muted-foreground sm:px-8">
        {hasScore && notes
          ? `A sua voz em notas: ${notes.length} palavras, em torno de ${centralNote(notes)}. Barra mais alta é nota mais aguda.`
          : "A partitura da sua voz aparece aqui quando o perfil estiver pronto."}
      </figcaption>
    </figure>
  )
}
