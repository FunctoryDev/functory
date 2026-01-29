#!/bin/bash
# Usage: ./update.sh "message de commit"

# Vérifie qu'un message a été fourni
if [ -z "$1" ]; then
  echo "❌ Usage: $0 \"message_de_commit\""
  exit 1
fi

MESSAGE="$1"

# Ajoute tous les fichiers
git add .

# Commit avec le message fourni
git commit -m "$MESSAGE"

# Push vers la remote 'cluster' (branche main)
git push cluster main
