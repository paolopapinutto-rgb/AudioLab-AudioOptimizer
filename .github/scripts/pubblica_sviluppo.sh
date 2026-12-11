#!/usr/bin/env bash
# Carica un file nella pre-release "sviluppo" (link fisso), spostando il tag
# sul commit appena compilato. Uso: pubblica_sviluppo.sh FILE
set -euo pipefail
FILE="$1"
TAG=sviluppo
REPO="$GITHUB_REPOSITORY"
VERSIONE=$(grep -m1 '^VERSIONE = ' src/main.py | cut -d'"' -f2)
# ora di Roma (su Windows il bash di GitHub non conosce i fusi orari)
if [ "${RUNNER_OS:-}" = "Windows" ]; then
  QUANDO=$(pwsh -NoProfile -Command "[System.TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTime]::UtcNow, 'W. Europe Standard Time').ToString('dd/MM/yyyy HH:mm')" | tr -d '\r')
else
  QUANDO=$(TZ=Europe/Rome date '+%d/%m/%Y %H:%M')
fi
BREVE="${GITHUB_SHA:0:7}"

# tag sul commit compilato
if gh api "repos/$REPO/git/refs/tags/$TAG" >/dev/null 2>&1; then
  gh api -X PATCH "repos/$REPO/git/refs/tags/$TAG" -f sha="$GITHUB_SHA" -F force=true >/dev/null
else
  gh api -X POST "repos/$REPO/git/refs" -f ref="refs/tags/$TAG" -f sha="$GITHUB_SHA" >/dev/null
fi

NOTE="Ultima versione compilata dal ramo main: **$VERSIONE** (commit $BREVE, $QUANDO).

Versione di prova, aggiornata automaticamente a ogni modifica. Non è una versione ufficiale."

if gh release view "$TAG" -R "$REPO" >/dev/null 2>&1; then
  gh release edit "$TAG" -R "$REPO" --prerelease --title "Versione di sviluppo" --notes "$NOTE" >/dev/null
else
  gh release create "$TAG" -R "$REPO" --prerelease --title "Versione di sviluppo" --notes "$NOTE" --verify-tag >/dev/null
fi
gh release upload "$TAG" "$FILE" -R "$REPO" --clobber
echo "Pubblicato: https://github.com/$REPO/releases/download/$TAG/$(basename "$FILE")"
