#!/usr/bin/env bash
# Add Tokyo Jungle to Steam, so it starts from Game Mode. Run once on the
# Deck, in Desktop Mode, with Steam running:
#   ~/TokyoJungle/add-to-steam.sh
# Adds two Non-Steam entries through SteamOS's own helper
# (steamos-add-to-steam, the same as Desktop Mode's "Add to Steam"):
#   Tokyo Jungle           quality: 3x render scale, steady 30 fps
#   Tokyo Jungle (60 fps)  performance: 1x, 60 fps
# Other presets: Launch Options "%command% balanced" (2x, 30 fps), and
# "%command% ps3-buttons" keeps the PS3 button prompts.
# Controls: Steam's default Deck layout for non-Steam games ("Gamepad")
# presents the Deck as an Xbox pad, which the game reads directly
# (A=Cross, B=Circle, X=Square, Y=Triangle, LB/RB=L1/R1, LT/RT=L2/R2,
# View=SELECT, Menu=START). If the controls do nothing, pick
# Controller settings > "Gamepad" for the entry.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ -x "$HERE/run.sh" ] || { echo "run.sh not found next to this script ($HERE)" >&2; exit 1; }
command -v steamos-add-to-steam >/dev/null 2>&1 || {
  echo "steamos-add-to-steam not found. In Steam: Games > Add a Non-Steam Game > Browse >" >&2
  echo "$HERE/run.sh (and $HERE/run-60fps.sh for the 60 fps entry)." >&2; exit 1; }
printf '#!/usr/bin/env bash\nexec "%s/run.sh" performance "$@"\n' "$HERE" > "$HERE/run-60fps.sh"
chmod +x "$HERE/run-60fps.sh"
add() {   # name, script, file
  if grep -aqsF "\"$HERE/$2\"" "$HOME"/.local/share/Steam/userdata/*/config/shortcuts.vdf; then
    echo "already in Steam: $1"; return; fi
  cat >"$HERE/$3" <<DESKTOP
[Desktop Entry]
Type=Application
Name=$1
Comment=Tokyo Jungle (PS3 recompilation)
Exec="$HERE/$2"
Path=$HERE
Terminal=false
Categories=Game;
DESKTOP
  chmod +x "$HERE/$3"
  steamos-add-to-steam "$HERE/$3"
  sleep 3   # one at a time: Steam reads a single hand-over file
}
add "Tokyo Jungle" run.sh TokyoJungle.desktop
add "Tokyo Jungle (60 fps)" run-60fps.sh TokyoJungle-60fps.desktop
echo "Added: look for Tokyo Jungle under Library > Non-Steam."
