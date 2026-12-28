// Floppa Browser: memory limits. Shared by the page and the worker.
export const MB = 1048576
const HOST = 'app.floppa.limits'

/** FloppaOS has a limiter of its own (System Settings, App limits). Where it is, it is the only one: this only shows and changes its settings */
export async function system(message) {
  try { return await chrome.runtime.sendNativeMessage(HOST, message) } catch { return null }
}
export const read = async () => ({ all: 0, tab: 0, ...(await chrome.storage.local.get(['all', 'tab'])) })

/** Memory of everything and of each tab's process, in MB */
export async function measure() {
  const list = Object.values(await chrome.processes.getProcessInfo([], true))
  const size = new Map(list.map(p => [p.id, (p.privateMemory || 0) / MB]))
  const tabs = []
  for (const tab of await chrome.tabs.query({})) {
    if (tab.discarded || tab.status === 'unloaded') continue
    try { const id = await chrome.processes.getProcessIdForTab(tab.id); tabs.push({ tab, id, mb: size.get(id) || 0 }) } catch {}
  }
  return { all: [...size.values()].reduce((a, b) => a + b, 0), tabs, size }
}

/** Never puts to sleep: what somebody looks at or listens to, what is pinned, and what says itself that it must stay */
export const may = t => !t.active && !t.audible && !t.pinned && t.autoDiscardable !== false && !t.discarded && t.status !== 'loading' && /^https?:|^file:/.test(t.url || '')

/** Which tabs go to sleep. Pure, so it can be tested: the biggest offenders of the tab limit first, then the ones not used for the longest time */
export function choose(now, limit) {
  const out = [], gone = new Map()
  let all = now.all
  const share = id => now.tabs.filter(t => t.id === id).length
  const sleep = t => {
    out.push(t.tab.id)
    // tabs of one website can share a process: its memory is free when the last one sleeps
    gone.set(t.id, (gone.get(t.id) || 0) + 1)
    all -= t.mb / share(t.id)
  }
  if (limit.tab) now.tabs.filter(t => t.mb > limit.tab && may(t.tab) && now.tabs.every(o => o.id !== t.id || may(o.tab))).forEach(sleep)
  if (limit.all) {
    for (const t of now.tabs.filter(t => may(t.tab) && !out.includes(t.tab.id)).sort((a, b) => (a.tab.lastAccessed || 0) - (b.tab.lastAccessed || 0))) {
      if (all <= limit.all) break
      sleep(t)
    }
  }
  return out
}

/** Chromium keeps the process of a sleeping tab for a long time, with all its memory. These hold nothing but sleeping tabs, so they can end */
export const leftover = (processes, asleep) => processes.filter(p => p.type === 'renderer' && p.tasks.length && p.tasks.every(t => asleep.has(t.tabId))).map(p => p.id)
export async function end() {
  const asleep = new Set((await chrome.tabs.query({ discarded: true })).map(t => t.id))
  if (!asleep.size) return
  for (const id of leftover(Object.values(await chrome.processes.getProcessInfo([], false)), asleep)) { try { await chrome.processes.terminate(id) } catch {} }
}
