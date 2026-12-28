/* Floppa Browser new tab page: added in front of Chromium's own script by installer/repack.py */
(() => {
  const engines = {
    DuckDuckGo: 'https://duckduckgo.com/?q=',
    Google: 'https://www.google.com/search?q=',
    Brave: 'https://search.brave.com/search?q=',
    Startpage: 'https://www.startpage.com/do/search?q=',
    Bing: 'https://www.bing.com/search?q=',
  };
  const q = document.querySelector('#q');
  const engine = document.querySelector('#engine');
  for (const name of Object.keys(engines)) {
    engine.add(new Option(name, name));
  }
  try {
    const saved = localStorage.getItem('engine');
    if (saved && Object.hasOwn(engines, saved)) {
      engine.value = saved;
    }
  } catch {
  }
  const label = () => {
    q.placeholder = `Search ${engine.value} or type a URL`;
  };
  label();
  engine.addEventListener('change', () => {
    label();
    try {
      localStorage.setItem('engine', engine.value);
    } catch {
    }
    q.focus();
  });
  q.addEventListener('keydown', e => {
    const text = q.value.trim();
    if (e.key !== 'Enter' || e.isComposing || !text) {
      return;
    }
    let url = engines[engine.value] + encodeURIComponent(text);
    if (/^(https?|chrome):\/\/\S+$/i.test(text)) {
      url = text;
    } else if (/^localhost(:\d+)?(\/\S*)?$/i.test(text)) {
      url = 'http://' + text;
    } else if (/^[^\s\/?#@]+\.[a-z]{2,}(:\d+)?([\/?#]\S*)?$/i.test(text)) {
      url = 'https://' + text;
    }
    window.location.href = url;
  });
  document.querySelector('#import').addEventListener('click', () => {
    window.location.href = 'floppabrowser-import:start';
  });
  // floppa/limits, built in by installer/repack.py
  document.querySelector('#limits').addEventListener('click', () => {
    window.location.href = 'chrome-extension://njbnnmbfeadaaocbkfepnlddknfjiloa/page.html';
  });
})();
