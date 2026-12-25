# wasm-agi-player

Plays AGI games in a web page: [ScummVM](https://www.scummvm.org/), with only
its AGI engine, compiled to WebAssembly, and a page around it with on-screen
keys.  It is made for the games on
[questive.wdlabs.com](https://questive.wdlabs.com), and is published at
<https://questive-tools.github.io/wasm-agi-player/>.

It has no games of its own.  The page which embeds it provides one, and it is
for games you may distribute.

## Embedding it

```html
<iframe id="player" src="https://questive-tools.github.io/wasm-agi-player/" allow="fullscreen"></iframe>
```

The two pages talk with `postMessage`:

| From | Message | |
|---|---|---|
| player | `{ type: 'agi-ready' }` | It is waiting for a game. |
| parent | `{ type: 'agi-load', id, files }` | Play this game. `files` has its files by name (`LOGDIR`, `VOL.0`, …) as `ArrayBuffer`s. |
| player | `{ type: 'agi-started' }` | |
| player | `{ type: 'agi-ended' }` | The game quit. The player offers to play it again. |
| player | `{ type: 'agi-error', message }` | |

- Answer **every** `agi-ready` with the game to play: the player reloads itself
  to play again, or when it is sent another game.
- `id` is made of letters, digits, `-` and `_`, and names the game's saves.  They
  are kept in the browser, apart from those of other games and other sites.
- Check that `event.source` is the frame's `contentWindow`.

[`test/host.html`](test/host.html) is a working example.

## Keys

Physical keys go to the game while it has the focus, and the on-screen keys send
the same events.  Shift+Tab leaves the game, as Tab is one of its keys.  On a
phone, commands can be typed in the field below the keys.

## Building

```sh
./build.sh                    # into dist/
python3 test/test_player.py   # needs Firefox, geckodriver and Pillow
BROWSER=chrome python3 test/test_player.py
```

On a machine without a graphics card, run the Firefox tests on a display such as
Xvfb, with `HEADLESS=no`, as [CI does](.github/workflows/ci.yml).

`build.sh` fetches the parts of the ScummVM release it names which the AGI engine
needs, applies [`scummvm.patch`](scummvm.patch), and runs ScummVM's own
Emscripten build.  To update ScummVM, change the tag and commit there.

On `main`, GitHub Actions builds, tests and publishes `dist/`.  Built files are
not committed.

## Licence

GPL version 3 or later, as ScummVM is: see [LICENSE](LICENSE).  The source which
the published player was built from is beside it, in
[`scummvm-agi-source.tar.xz`](https://questive-tools.github.io/wasm-agi-player/scummvm-agi-source.tar.xz).
ScummVM's authors do not make or support this player.

The games in `test/games` are under the MIT licence.
