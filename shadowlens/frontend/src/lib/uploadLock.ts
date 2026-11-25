// Whether an upload batch is running (issue #67, PR 6). The organisation
// switcher reads it: switching remounts the page and would cut the batch short.
import { useSyncExternalStore } from 'react'

let busy = false
const listeners = new Set<() => void>()

export function setUploadBusy(value: boolean) {
  if (busy === value) return
  busy = value
  listeners.forEach(listener => listener())
}

const subscribe = (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener) } }
export const useUploadBusy = () => useSyncExternalStore(subscribe, () => busy)
