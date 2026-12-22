#!/bin/sh
# Копія бази в ~/backups, старші за 7 днів видаляються
set -eu
cd "$(dirname "$0")/.."

dir="$HOME/backups"
file="$dir/photoshare-$(date +%F-%H%M).dump"
mkdir -p "$dir"
chmod 700 "$dir"

docker compose -f docker-compose.prod.yml exec -T db \
    pg_dump -U photoshare -Fc photoshare > "$file.tmp"
mv "$file.tmp" "$file"
find "$dir" -name 'photoshare-*.dump' -mtime +7 -delete
