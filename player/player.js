// The page around ScummVM.  The page which embeds this one gives it a game:
//
//   player -> parent  { type: 'agi-ready' }
//   parent -> player  { type: 'agi-load', id, files }
//   player -> parent  { type: 'agi-started' }
//   player -> parent  { type: 'agi-ended' }
//   player -> parent  { type: 'agi-error', message }
//
// files has the game's files by name, as ArrayBuffers, and id names the
// directory its saves are kept in.  The player starts afresh for each game, so
// loading another one, or playing again, sends agi-ready again: answer each
// agi-ready with the game to play.
'use strict';

const $ = id => document.getElementById(id);
const canvas = $('canvas');
let loaded = false;
let over = false;

function tell(message) {
  if (window.parent !== window) window.parent.postMessage(message, '*');
}

function show(text, again = false) {
  $('text').textContent = text;
  $('again').hidden = !again;
  $('message').hidden = false;
}

function fail(message) {
  if (over) return;
  over = true;
  show(`The game could not be played: ${message}`, true);
  tell({ type: 'agi-error', message });
}

function load(origin, id, files) {
  const names = Object.keys(files);
  if (!/^[A-Za-z0-9_-]{1,100}$/.test(id)) throw new Error('bad game id');
  if (!names.length || names.some(name => !/^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)?$/.test(name))) throw new Error('bad file names');

  loaded = true;
  // ScummVM needs it, and would only wait
  const test = document.createElement('canvas');
  if (!test.getContext('webgl2') && !test.getContext('webgl')) throw new Error('this browser has no WebGL graphics, or they are turned off');
  show('Loading…');
  const site = origin.replace(/[^A-Za-z0-9.-]+/g, '_');
  const savePath = `/home/web_user/saves/${site}/${id}`;

  window.Module = {
    canvas,
    savePath,
    arguments: ['--path=/game', `--savepath=${savePath}`, '--auto-detect'],
    preRun: [() => {
      FS.mkdir('/game');
      for (const name of names) FS.writeFile(`/game/${name}`, new Uint8Array(files[name]));
    }],
    print: text => {
      console.log(text);
      if (text.startsWith('Emulating Sierra AGI')) {
        $('message').hidden = true;
        canvas.focus();
        tell({ type: 'agi-started' });
      }
    },
    printErr: text => console.warn(text),
    setStatus: () => {},
    onAbort: what => fail(String(what)),
    onGameEnd: status => {
      if (status !== 0) return fail('ScummVM did not recognise it');
      if (over) return;
      over = true;
      show('The game has ended.', true);
      $('again').focus();
      tell({ type: 'agi-ended' });
    },
  };

  const script = document.createElement('script');
  script.src = 'scummvm.js';
  script.onerror = () => fail('ScummVM did not load');
  document.body.append(script);
}

window.addEventListener('message', event => {
  if (event.source !== window.parent || event.source === window || event.data?.type !== 'agi-load') return;
  // ScummVM can only be started once in a page
  if (loaded) return location.reload();
  try {
    load(event.origin, String(event.data.id), event.data.files || {});
  } catch (error) {
    fail(error.message);
  }
});

$('again').addEventListener('click', () => location.reload());
canvas.addEventListener('webglcontextlost', () => fail('the browser stopped its graphics'));
canvas.addEventListener('contextmenu', event => event.preventDefault());

// ---- keys

// ScummVM listens for keys on the window, and takes every one.  This runs
// first, and keeps those meant for the controls from it.  Shift+Tab leaves the
// game, as Tab alone is one of its keys.
for (const type of ['keydown', 'keypress', 'keyup']) {
  window.addEventListener(type, event => {
    if (!event.isTrusted) return;
    const target = event.target instanceof Element ? event.target : document.body;
    const typing = target.id === 'line' && !/^F\d+$/.test(event.key);
    const button = target.closest('button, a') && ['Enter', ' ', 'Tab'].includes(event.key);
    if (typing || button || (event.key === 'Tab' && event.shiftKey)) event.stopImmediatePropagation();
  }, true);
}

function send(type, key, code, keyCode) {
  const event = new KeyboardEvent(type, {
    key, code, keyCode, which: keyCode, charCode: type === 'keypress' ? keyCode : 0, bubbles: true, cancelable: true,
  });
  window.dispatchEvent(event);
}

const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function press(key, code, keyCode) {
  send('keydown', key, code, keyCode);
  await pause(60);
  send('keyup', key, code, keyCode);
  await pause(20);
}

const KEYS = [
  ['Esc', 'Escape', 'Escape', 27],
  ...Array.from({ length: 10 }, (_, i) => [`F${i + 1}`, `F${i + 1}`, `F${i + 1}`, 112 + i]),
  ['Tab', 'Tab', 'Tab', 9],
  ['←', 'ArrowLeft', 'ArrowLeft', 37, 'Left'],
  ['↑', 'ArrowUp', 'ArrowUp', 38, 'Up'],
  ['↓', 'ArrowDown', 'ArrowDown', 40, 'Down'],
  ['→', 'ArrowRight', 'ArrowRight', 39, 'Right'],
  ['Enter', 'Enter', 'Enter', 13],
];

for (const [label, key, code, keyCode, name] of KEYS) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.dataset.key = key;
  if (name) button.setAttribute('aria-label', name);
  let down = false;
  const release = () => {
    if (!down) return;
    down = false;
    button.classList.remove('down');
    send('keyup', key, code, keyCode);
  };
  button.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    // leave the keyboard with the game
    event.preventDefault();
    canvas.focus();
    try { button.setPointerCapture(event.pointerId); } catch { /* already released */ }
    down = true;
    button.classList.add('down');
    send('keydown', key, code, keyCode);
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(type, release);
  // from a keyboard or a screen reader, rather than a pointer
  button.addEventListener('click', event => { if (event.detail === 0) press(key, code, keyCode); });
  button.addEventListener('contextmenu', event => event.preventDefault());
  $('keys').append(button);
}

if (document.fullscreenEnabled) {
  const button = document.createElement('button');
  button.type = 'button';
  button.id = 'fullscreen';
  button.textContent = 'Full screen';
  button.addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen().then(() => canvas.focus(), () => {});
  });
  document.addEventListener('fullscreenchange', () => {
    button.textContent = document.fullscreenElement ? 'Leave full screen' : 'Full screen';
  });
  $('keys').append(button);
}

// For phones, whose keyboards do not send key events for each letter.
$('type').addEventListener('submit', async event => {
  event.preventDefault();
  const text = $('line').value;
  $('line').value = '';
  for (const c of text) {
    if (c < ' ' || c > '~') continue;
    const code = /[a-z]/i.test(c) ? `Key${c.toUpperCase()}` : /\d/.test(c) ? `Digit${c}` : c === ' ' ? 'Space' : '';
    const keyCode = /[a-z0-9 ]/i.test(c) ? c.toUpperCase().charCodeAt(0) : 0;
    send('keydown', c, code, keyCode);
    send('keypress', c, code, c.charCodeAt(0));
    await pause(30);
    send('keyup', c, code, keyCode);
  }
  await press('Enter', 'Enter', 13);
});

tell({ type: 'agi-ready' });
