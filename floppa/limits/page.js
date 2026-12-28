import { measure, read, system } from './core.js'
const $ = id => document.getElementById(id)
const size = mb => mb >= 1024 ? `${Math.round(mb / 102.4) / 10} GB` : `${Math.round(mb)} MB`
let os = null

function row(id, steps, now, set, word = size) {
  const all = [0, ...new Set([...steps, ...(now ? [now] : [])])].sort((a, b) => a - b)
  $(id).replaceChildren(...all.map(n => {
    const b = document.createElement('button')
    b.textContent = n ? word(n) : 'No limit'
    b.setAttribute('aria-pressed', n === now)
    b.onclick = async () => { await set(n); show() }
    return b
  }))
}
async function show() {
  os = await system({ facts: true })
  const total = os?.total || (await chrome.system.memory.getInfo()).capacity / 1048576
  const steps = [2048, 3072, 4096, 6144, 8192].filter(n => n < total)
  const mine = os?.apps?.find(a => a.id === 'browser')
  if (mine) {
    const set = key => n => system({ set: [key, n] })
    row('all', steps, mine.limit, set('browser'))
    row('tab', [256, 512, 1024, 2048], os.tab, set('tab'))
    row('cpu', [10, 25, 50, 75], mine.cpu, set('browser-cpu'), n => `${n} %`)
    $('cpu-box').hidden = false
    $('say').textContent = 'FloppaOS does this, so it is the same setting as in System Settings, App limits. Nothing is closed: what was not used for long is packed smaller.'
  } else {
    const now = await read()
    row('all', steps, now.all, n => chrome.storage.local.set({ all: n }))
    row('tab', [256, 512, 1024, 2048], now.tab, n => chrome.storage.local.set({ tab: n }))
    $('say').textContent = 'Over a limit, tabs you have not used for the longest time go to sleep and load again when you click them. Never the one you look at, pinned ones, or ones that play sound.'
  }
  const m = await measure()
  const big = m.tabs.reduce((a, t) => t.mb > (a?.mb || 0) ? t : a, null)
  $('now').textContent = `Uses ${size(m.all)} now.` + (big ? ` The biggest tab uses ${size(big.mb)}: ${(big.tab.title || '').slice(0, 60)}` : '')
}
show()
setInterval(() => document.hidden || show(), 5000)
