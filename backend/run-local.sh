#!/usr/bin/env bash

set -e

cd "$(dirname "$0")"

if [ ! -f ".env.local" ]; then
  echo "Error: backend/.env.local not found"
  exit 1
fi

set -a
source .env.local
set +a

echo "Starting Legal AI Agent Backend..."
mvn spring-boot:run
