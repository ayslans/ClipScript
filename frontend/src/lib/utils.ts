export { cn } from "cn"

export const formatDate = (value: string) =>
  new Date(value).toLocaleString("pt-BR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
