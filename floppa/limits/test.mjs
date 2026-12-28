// node test.mjs
import assert from 'node:assert/strict'
import { leftover, choose } from './core.js'
const t = (id, mb, x = {}, process = id) => ({ id: process, mb, tab: { id, url: 'https://x', status: 'complete', lastAccessed: id, ...x } })
const now = tabs => ({ all: 400 + [...new Map(tabs.map(x => [x.id, x.mb])).values()].reduce((a, b) => a + b, 0), tabs })
assert.deepEqual(choose(now([t(1, 900), t(2, 100)]), { all: 0, tab: 0 }), [])
assert.deepEqual(choose(now([t(1, 900), t(2, 100)]), { all: 0, tab: 512 }), [1])
// looked at, playing music, pinned: stay, whatever they take
assert.deepEqual(choose(now([t(1, 900, { active: true }), t(2, 900, { audible: true }), t(3, 900, { pinned: true })]), { all: 500, tab: 256 }), [])
// the oldest first, and only as many as needed
assert.deepEqual(choose(now([t(3, 300), t(1, 300), t(2, 300)]), { all: 1100, tab: 0 }), [1])
assert.deepEqual(choose(now([t(3, 300), t(1, 300), t(2, 300)]), { all: 750, tab: 0 }), [1, 2])
// one process for two tabs, one of them is looked at: sleeping the other frees nothing for the tab limit
assert.deepEqual(choose(now([t(1, 900, {}, 7), t(2, 900, { active: true }, 7)]), { all: 0, tab: 512 }), [])
console.log('ok choose')

{
  const p = (id, type, ...tabs) => ({ id, type, tasks: tabs.map(tabId => ({ tabId })) })
  const got = leftover([p(1, 'renderer', 5), p(2, 'renderer', 5, 6), p(3, 'renderer', undefined), p(4, 'browser', 5), p(5, 'renderer', 5, undefined), p(6, 'renderer'), p(7, 'renderer', 5, 7)], new Set([5, 7]))
  if (got.join() !== '1,7') throw new Error('leftover ' + got)
  console.log('ok leftover')
}
