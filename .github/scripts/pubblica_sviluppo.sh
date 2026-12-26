#!/usr/bin/env bash
# Pubblica i file compilati nella release ufficiale v<VERSIONE> (dalla 2.0 non
# c'è più la pre-release "sviluppo"). Uso: pubblica_sviluppo.sh FILE [FILE...]
# - Le note sono NOTE_RELEASE.md più una riga finale «**App X**, richiede **base N**»
#   che il pulsante Aggiorna del programma legge (releases/latest).
# - Se la release non esiste la crea (tag v<versione> su questo commit). Se esiste
#   già da un altro commit aggiunge solo i file che mancano (per esempio il Mac
#   Apple Silicon compilato dopo), senza toccare gli altri.
# - Le note della vecchia pagina "sviluppo" vengono aggiornate perché i programmi
#   con la base 2 sappiano che c'è una versione nuova da scaricare per intero.
set -euo pipefail
REPO="$GITHUB_REPOSITORY"
VERSIONE=$(grep -m1 '^VERSIONE = ' src/main.py | cut -d'"' -f2)
BASE_MINIMA=$(grep -m1 '^BASE_MINIMA = ' src/main.py | sed 's/[^0-9]*\([0-9]*\).*/\1/')
if [ "${GITHUB_REF_TYPE:-}" = "tag" ] && [[ "${GITHUB_REF_NAME:-}" == v* ]]; then
  UFF="$GITHUB_REF_NAME"
else
  UFF="v$VERSIONE"
fi
[[ "${UFF#v}" =~ ^[0-9]+(\.[0-9]+)*$ ]] || { echo "Versione non valida: $UFF"; exit 1; }
PAGINA="https://github.com/$REPO/releases/latest"

# note della release
NOTE_FILE="$(mktemp)"
if [ -f NOTE_RELEASE.md ] && head -1 NOTE_RELEASE.md | grep -qx "# AudioLab - AudioOptimizer ${UFF#v}"; then
  cat NOTE_RELEASE.md > "$NOTE_FILE"
else
  echo "Attenzione: NOTE_RELEASE.md non è intestato alla versione ${UFF#v}, note minime."
  printf '# AudioLab - AudioOptimizer %s\n' "${UFF#v}" > "$NOTE_FILE"
fi
printf '\n---\nPer il pulsante Aggiorna: **App %s**, richiede **base %s**.\n' "${UFF#v}" "$BASE_MINIMA" >> "$NOTE_FILE"

commit_del_tag() {  # commit del tag, oppure niente se il tag non esiste
  local v
  v=$(gh api "repos/$REPO/git/refs/tags/$1" --jq '.object.sha // empty' 2>/dev/null) || v=""
  [[ "$v" =~ ^[0-9a-f]{40}$ ]] && echo "$v" || true
}
COMMIT_UFF=$(commit_del_tag "$UFF")
if [ -z "$COMMIT_UFF" ] || ! gh release view "$UFF" -R "$REPO" >/dev/null 2>&1; then
  gh release create "$UFF" -R "$REPO" --target "$GITHUB_SHA" --title "AudioOptimizer ${UFF#v}" \
    --notes-file "$NOTE_FILE" --latest || true   # due lavori insieme: lo crea il primo
  sleep 5
  COMMIT_UFF=$(commit_del_tag "$UFF")
fi
if [ "$COMMIT_UFF" = "$GITHUB_SHA" ]; then
  for FILE in "$@"; do
    for prova in 1 2 3 4 5; do
      if gh release upload "$UFF" "$FILE" -R "$REPO" --clobber; then break; fi
      [ "$prova" = 5 ] && exit 1
      sleep 10
    done
    echo "Release $UFF: https://github.com/$REPO/releases/download/$UFF/$(basename "$FILE")"
  done
else
  PRESENTI=$(gh release view "$UFF" -R "$REPO" --json assets --jq '.assets[].name' 2>/dev/null || true)
  for FILE in "$@"; do
    if printf '%s\n' "$PRESENTI" | grep -qx "$(basename "$FILE")"; then
      echo "Release $UFF: $(basename "$FILE") c'è già, non lo tocco."
    else
      gh release upload "$UFF" "$FILE" -R "$REPO"
      echo "Release $UFF: aggiunto https://github.com/$REPO/releases/download/$UFF/$(basename "$FILE")"
    fi
  done
fi
gh release edit "$UFF" -R "$REPO" --notes-file "$NOTE_FILE" >/dev/null

# vecchia pagina "sviluppo": solo le note, per i programmi con la base 2
if gh release view sviluppo -R "$REPO" >/dev/null 2>&1; then
  gh release edit sviluppo -R "$REPO" --prerelease --title "Versione di sviluppo (non più aggiornata)" --notes \
"Ultima versione: **App ${UFF#v}**, richiede **base $BASE_MINIMA**.

Questa pagina non viene più aggiornata. Scarica il programma completo dall'ultima release ufficiale:
$PAGINA

Dopo averlo installato, il pulsante Aggiorna del programma prende da solo le versioni nuove." >/dev/null
fi
