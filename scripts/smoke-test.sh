#!/usr/bin/env bash
set -euo pipefail
EXPECTED="$1"
URL="http://localhost:8000/health"

sleep 3

for i in $(seq 1 20); do
  if BODY=$(curl -fs "$URL" 2>/dev/null); then
    if echo "$BODY" | grep -q "\"version\":\"${EXPECTED}\""; then
      echo "✅ Test de fumée OK : $URL répond avec la version ${EXPECTED}"
      echo "Réponse : $BODY"
      if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
        {
          echo "### ✅ Test de fumée réussi"
          echo "- URL : \`$URL\`"
          echo "- Version attendue : **${EXPECTED}**"
          echo "- Réponse : \`$BODY\`"
          echo "- Date : $(date '+%d/%m/%Y %H:%M:%S')"
        } >> "$GITHUB_STEP_SUMMARY"
      fi
      exit 0
    fi
    echo "❌ Version inattendue : $BODY"; exit 1
  fi
  sleep 2
done

echo "❌ L'application ne répond pas après 20 tentatives"; exit 1