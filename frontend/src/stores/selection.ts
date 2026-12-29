import { create } from "zustand"
import { persist } from "zustand/middleware"

type Selection = { jobId: string | null; select: (jobId: string) => void }

export const useSelection = create<Selection>()(
  persist((set) => ({ jobId: null, select: (jobId) => set({ jobId }) }), { name: "clipscript-selection" }),
)
