// Looks every 30 seconds while a limit is set. Without one only every 10 minutes, for a moment: Memory Saver puts tabs to sleep,
// but Chromium keeps their memory (measured: still all of it after 8 minutes), so what is left of them ends here
import { choose, end, measure, read, system } from './core.js'

async function look() {
  const limit = await read()
  if (!limit.all && !limit.tab) return
  for (const id of choose(await measure(), limit)) { try { await chrome.tabs.discard(id) } catch {} }
  await end()
}
async function plan() {
  const limit = await read()
  const own = (limit.all || limit.tab) && !(await system({ facts: true }))
  if (own) await chrome.alarms.create('look', { periodInMinutes: 0.5 }); else await chrome.alarms.clear('look')
  if (!(await chrome.alarms.get('tidy'))) await chrome.alarms.create('tidy', { periodInMinutes: 10 })
  if (own) look()
}
// FloppaOS has an emoji picker: right-click in a text field opens it, as on Windows, where Chromium brings that entry itself
async function menu() {
  const facts = await system({ facts: true })
  await chrome.contextMenus.removeAll()
  if (facts?.emoji) chrome.contextMenus.create({ id: 'emoji', title: 'Emoji', contexts: ['editable'] })
}
chrome.contextMenus.onClicked.addListener(() => system({ open: 'emoji' }))
chrome.runtime.onStartup.addListener(menu)
chrome.runtime.onInstalled.addListener(menu)
chrome.alarms.onAlarm.addListener(a => a.name === 'look' ? look() : end())
chrome.storage.onChanged.addListener(plan)
chrome.runtime.onStartup.addListener(plan)
chrome.runtime.onInstalled.addListener(plan)
