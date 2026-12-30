// Executa os movimentos de MOTIONS, escrito pelo composition.py na linha anterior. Só dados mudam entre vídeos.
const tl = gsap.timeline({ paused: true })
const CENTER = "50% 50%"
const DEPTH = { background: 0.45, middle: 0.85, front: 1.3, title: 0.3 }
const all = (selector) => [...document.querySelectorAll(selector)]
const letters = (target) =>
  Array.from({ length: 40 }, (_, i) => `.${target.slice(1)}-${i}`).filter((letter) => document.querySelector(letter))

const PLAY = {
  letters_fall(target, at, duration) {
    const list = letters(target)
    const size = duration - 0.032 * list.length
    list.forEach((letter, i) => {
      const from = { y: -260, rotation: i % 2 ? 24 : -24, scale: 0.5, opacity: 0, transformOrigin: "50% 100%" }
      tl.fromTo(letter, from, { y: 0, rotation: 0, scale: 1, opacity: 1, duration: size, ease: "back.out(1.9)" }, at + i * 0.032)
    })
  },
  letters_slam(target, at, duration) {
    const list = letters(target)
    const size = duration - 0.032 * list.length
    list.forEach((letter, i) => {
      const from = { scale: 2.3, opacity: 0, rotation: i % 2 ? 10 : -10, transformOrigin: CENTER }
      tl.fromTo(letter, from, { scale: 1, opacity: 1, rotation: 0, duration: size, ease: "expo.in" }, at + i * 0.032)
    })
  },
  letters_drop(target, at, duration) {
    letters(target).forEach((letter, i) => {
      const to = { y: 900 + ((i * 71) % 300), x: (i - 5) * 46, rotation: (i % 2 ? 1 : -1) * (90 + i * 17) }
      tl.to(letter, { ...to, opacity: 0, duration: duration * 0.8, ease: "power2.in" }, at + ((i * 37) % 11) * duration * 0.018)
    })
  },
  jump(target, at, duration, { height = 760 }) {
    const step = duration / 0.93
    const from = { y: height, scaleY: 1.3, scaleX: 0.8, transformOrigin: "50% 100%" }
    tl.fromTo(target, from, { y: -46, scaleY: 1.08, scaleX: 0.95, duration: 0.3 * step, ease: "power3.out" }, at)
    tl.to(target, { y: 0, scaleY: 0.86, scaleX: 1.1, duration: 0.13 * step, ease: "power2.in" }, at + 0.3 * step)
    tl.to(target, { scaleY: 1, scaleX: 1, duration: 0.5 * step, ease: "elastic.out(1.1,.45)" }, at + 0.43 * step)
  },
  pop(target, at, duration, { stagger = 0 }) {
    const size = duration - stagger * (all(target).length - 1)
    const to = { scale: 1, duration: size, stagger, ease: "back.out(2.2)" }
    tl.fromTo(target, { scale: 0, transformOrigin: CENTER }, to, at)
  },
  // "from_*" é de onde vem; "to_*", para onde vai. Sem eles, o repouso.
  slide(target, at, duration, options) {
    const { ease = "back.out(1.5)", stagger = 0 } = options
    const side = (name) => ({
      x: options[`${name}_x`] ?? 0,
      y: options[`${name}_y`] ?? 0,
      rotation: options[`${name}_rotation`] ?? 0,
      scale: options[`${name}_scale`] ?? 1,
    })
    const size = duration - stagger * (all(target).length - 1)
    const to = { ...side("to"), duration: size, ease, stagger }
    tl.fromTo(target, { ...side("from"), transformOrigin: CENTER }, to, at)
  },
  bob(target, at, duration, { y = -14, rotation = 2, beat = 0.6 }) {
    const repeat = Math.max(1, 2 * Math.floor(duration / beat / 2) - 1)
    const to = { y, rotation, transformOrigin: "50% 100%", duration: duration / (repeat + 1), yoyo: true, repeat }
    tl.to(target, { ...to, ease: "sine.inOut" }, at)
  },
  blink(target, at, duration) {
    tl.to(target, { scaleY: 0.1, transformOrigin: CENTER, duration: duration / 2, yoyo: true, repeat: 1 }, at)
  },
  spin(target, at, duration, { from = 0, to = 34, ease = "none" }) {
    tl.fromTo(target, { rotation: from, svgOrigin: "0 0" }, { rotation: to, duration, ease }, at)
  },
  wave(target, at, duration, { x = 128, y = 190, angle = -26, beat = 0.15 }) {
    const repeat = Math.max(1, 2 * Math.floor(duration / beat / 2) - 1)
    const to = { rotation: angle, duration: duration / (repeat + 1), repeat, yoyo: true, ease: "sine.inOut" }
    tl.fromTo(target, { rotation: 0, svgOrigin: `${x} ${y}` }, to, at)
  },
  draw(target, at, duration, { length = 1000, ease = "power2.inOut" }) {
    tl.fromTo(target, { opacity: 0 }, { opacity: 1, duration: 0.01 }, at)
    tl.fromTo(target, { attr: { "stroke-dashoffset": length } }, { attr: { "stroke-dashoffset": 0 }, duration, ease }, at)
  },
  fade(target, at, duration, { from = 0, to = 1 }) {
    tl.fromTo(target, { opacity: from }, { opacity: to, duration, ease: "none" }, at)
  },
  grow(target, at, duration, { stagger = 0 }) {
    const size = duration - stagger * (all(target).length - 1)
    const to = { scaleY: 1, duration: size, stagger, ease: "back.out(1.6)" }
    tl.fromTo(target, { scaleY: 0, transformOrigin: "50% 100%" }, to, at)
  },
  ring(target, at, duration) {
    // Sem immediateRender: false, o anel apareceria antes da hora.
    const from = { scale: 0.1, opacity: 1, transformOrigin: CENTER, attr: { "stroke-width": 70 } }
    const to = { scale: 1.9, opacity: 0, attr: { "stroke-width": 2 }, duration, ease: "expo.out", immediateRender: false }
    tl.fromTo(target, from, to, at)
  },
  sparks(target, at, duration, { reach = 420 }) {
    const rays = `${target} rect`
    const from = { y: -40, scaleY: 0.3, opacity: 1, transformOrigin: "50% 100%" }
    const to = { y: -reach, scaleY: 1.5, duration: duration * 0.8, ease: "expo.out", immediateRender: false }
    tl.fromTo(rays, from, to, at)
    tl.to(rays, { scaleY: 0, opacity: 0, duration: duration * 0.35 }, at + duration * 0.65)
  },
  particles(target, at, duration) {
    all(`${target}-bit`.replace("#", ".")).forEach((bit, i) => {
      const speed = Number(bit.dataset.v)
      const to = { x: (i % 2 ? 70 : -70) * speed, y: -260 * speed, rotation: i % 2 ? 200 : -200, duration, ease: "none" }
      tl.fromTo(bit, { x: 0, y: 90 * speed, rotation: 0 }, to, at)
    })
  },
  confetti(target, at, duration) {
    all(`${target}-bit`.replace("#", ".")).forEach((bit, i) => {
      const angle = -Math.PI * (0.04 + (0.92 * ((i * 17) % 53)) / 53)
      const reach = 520 + ((i * 97) % 640)
      const [x, y] = [Math.cos(angle) * reach, Math.sin(angle) * reach]
      const out = { x, y, opacity: 1, rotation: 260 + i * 31, duration: duration * 0.4, ease: "expo.out", immediateRender: false }
      tl.fromTo(bit, { x: 0, y: 0, opacity: 0, rotation: 0 }, out, at)
      const fall = { x: x * 1.12, y: y + 620, rotation: 620 + i * 41, scaleX: -1, duration: duration * 0.6, ease: "power1.in" }
      tl.to(bit, fall, at + duration * 0.4)
    })
  },
  camera(target, at, duration, { zoom = 1, x = 0, y = 0, ease = "sine.inOut" }) {
    for (const [layer, depth] of Object.entries(DEPTH)) {
      const to = { scale: 1 + (zoom - 1) * depth, x: x * depth, y: y * depth, duration, ease }
      tl.to(`${target}-${layer}`, to, at)
    }
  },
  shake(target, at, duration, { force = 16 }) {
    const steps = [[1, -1], [-1, 0.7], [0.6, 0.5], [-0.4, -0.3], [0, 0]]
    steps.forEach(([x, y], i) => {
      const to = { x: x * force, y: y * force, rotation: (x * force) / 26, duration: duration / 5, ease: "none" }
      tl.to(`${target}-stage`, to, at + (i * duration) / 5)
    })
  },
  // Trocas de cena: "at" é o instante do corte, no meio do movimento.
  whip(target, at, duration, { previous }) {
    const [out, into, start] = [`${previous}-stage`, `${target}-stage`, at - duration / 2]
    tl.set([out, into], { filter: "url(#whip-blur)" }, start)
    tl.to("#whip-amount", { attr: { stdDeviation: "95 0" }, duration: duration / 2, ease: "power2.in" }, start)
    tl.to("#whip-amount", { attr: { stdDeviation: "0 0" }, duration: duration / 2, ease: "power2.out" }, at)
    tl.to(out, { xPercent: -112, duration, ease: "power3.inOut" }, start)
    tl.fromTo(into, { xPercent: 112 }, { xPercent: 0, duration, ease: "power3.inOut" }, start)
    tl.set([out, into], { filter: "none" }, at + duration / 2 + 0.01)
  },
  iris(target, at, duration) {
    const grow = (disc, delay, size) => {
      tl.set(disc, { opacity: 1 }, at - delay)
      tl.fromTo(disc, { scale: 0 }, { scale: 13, duration: size, ease: "power2.in", immediateRender: false }, at - delay)
      tl.set(disc, { opacity: 0 }, at + 0.13)
    }
    grow("#iris-outer", 0.24, 0.3)
    grow("#iris-inner", 0.16, 0.28)
    const stage = `${target}-stage`
    tl.fromTo(stage, { opacity: 0 }, { opacity: 1, duration: 0.001 }, at - 0.03)
    const to = { clipPath: "circle(1300px at 540px 930px)", duration, ease: "power2.inOut" }
    tl.fromTo(stage, { clipPath: "circle(0px at 540px 930px)" }, to, at - 0.06)
  },
  dive(target, at, duration, { previous }) {
    tl.to(`${previous}-stage`, { scale: 5.5, rotation: 7, duration: 0.24, ease: "expo.in" }, at - 0.24)
    tl.to("#flash", { opacity: 0.95, duration: 0.1, ease: "power2.in" }, at - 0.1)
    tl.to("#flash", { opacity: 0, duration: 0.3 }, at + 0.01)
    const stage = `${target}-stage`
    tl.fromTo(stage, { opacity: 0 }, { opacity: 1, duration: 0.001 }, at)
    tl.fromTo(stage, { scale: 0.55, rotation: -8 }, { scale: 1, rotation: 0, duration, ease: "expo.out" }, at)
  },
}

for (const { kind, target, at, duration, options } of MOTIONS.motions) PLAY[kind](target, at, duration, options)

tl.fromTo("#brand", { y: -260 }, { y: 0, duration: 0.6, ease: "back.out(1.6)" }, 0.02)
MOTIONS.captions.forEach(({ start, end, words }, k) => {
  const line = `#caption-${k}`
  tl.set(line, { opacity: 1 }, start)
  tl.fromTo(line, { scale: 0.82, y: 34 }, { scale: 1, y: 0, duration: 0.22, ease: "back.out(2.4)" }, start)
  tl.set(line, { opacity: 0 }, end)
  words.forEach((time, j) => {
    const [word, next] = [`#caption-${k}-${j}`, words[j + 1] ?? end]
    const size = Math.min(0.1, Math.max(next - time, 0.02) * 0.6)
    tl.fromTo(`${word} i`, { scaleX: 0, transformOrigin: "0% 50%" }, { scaleX: 1, duration: size, ease: "power3.out" }, time)
    tl.to(word, { scale: 1.1, rotation: j % 2 ? 1.6 : -1.6, duration: 0.08, ease: "power2.out" }, time)
    if (j === words.length - 1) return
    tl.set(`${word} i`, { scaleX: 0 }, next)
    tl.to(word, { scale: 1, rotation: 0, duration: 0.12 }, next)
  })
})
tl.set({}, {}, MOTIONS.duration)
window.__timelines = window.__timelines || {}
window.__timelines["main"] = tl
