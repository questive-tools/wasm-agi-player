#!/bin/bash
# Build the player into dist/.  Needs git, make, python3, curl and wget, and
# about 3 GB in build/.  The Emscripten SDK is downloaded by ScummVM's script.
set -euo pipefail

SCUMMVM_TAG=v2026.4.0
SCUMMVM_COMMIT=7d2709da5136866589f7602f5f5a7b17de03420e

cd "$(dirname "$0")"
ROOT=$PWD
SRC=$ROOT/build/scummvm-agi
JOBS=${JOBS:-$(nproc)}

# Only what the AGI engine needs: the whole source is over 200 MB compressed.
if [ ! -d "$SRC/.git" ]; then
  git clone --quiet --depth 1 --branch "$SCUMMVM_TAG" --filter=blob:none --no-checkout \
    -c advice.detachedHead=false https://github.com/scummvm/scummvm.git "$SRC"
  # configure always lists the SCUMM engine first, in place of AGI if it has
  # no description of it.
  git -C "$SRC" sparse-checkout set --no-cone \
    '/*' '!/engines/*/*' '/engines/agi/*' '/engines/scumm/configure.engine' '!/dists/*/' '/dists/emscripten/' \
    '!/devtools/' '!/test/' '!/doc/' '!/po/' '!/icons/*' '/icons/scummvm.xpm' '!/gui/themes/*/'
  git -C "$SRC" checkout --quiet "$SCUMMVM_TAG"
fi
[ "$(git -C "$SRC" rev-parse HEAD)" = "$SCUMMVM_COMMIT" ] ||
  { echo "$SCUMMVM_TAG is not commit $SCUMMVM_COMMIT" >&2; exit 1; }
git -C "$SRC" checkout --quiet .
git -C "$SRC" apply "$ROOT/scummvm.patch"
sed -i "s/^  num_cpus=.*/  num_cpus=$JOBS/" "$SRC/dists/emscripten/build.sh"

rm -rf dist
mkdir -p dist/data

# Pack the source before building in it, so that it is exactly what is built.
tar -C build --exclude=.git --exclude-from=<(git -C "$SRC" ls-files --others --directory | sed 's|^|scummvm-agi/|; s|/$||') \
  -cJf dist/scummvm-agi-source.tar.xz scummvm-agi

(
  cd "$SRC"
  ./dists/emscripten/build.sh configure \
    --disable-all-engines --enable-engine=agi --disable-all-unstable-engines \
    --disable-detection-full --enable-release-mode \
    --disable-mt32emu --disable-lua --disable-nuked-opl --disable-scalers \
    --disable-hq-scalers --disable-edge-scalers --disable-translation \
    --disable-cloud --disable-tts --disable-bink --disable-opengl-game
  ./dists/emscripten/build.sh make
)

cp "$SRC/scummvm.js" "$SRC/scummvm.wasm" dist/
cp "$SRC/COPYING" dist/COPYING.txt
cp player/* dist/
# ScummVM looks for its own data and settings here
echo '{}' > dist/data/index.json
# AGI's own prompts for saving, which work from the keyboard, and are the ones
# that the Questive tutorial describes
printf '[scummvm]\noriginalsaveload=true\n' > dist/scummvm.ini
chmod 644 dist/scummvm.wasm
sed -i "s/@SCUMMVM_VERSION@/${SCUMMVM_TAG#v}/g" dist/index.html
ls -l dist
