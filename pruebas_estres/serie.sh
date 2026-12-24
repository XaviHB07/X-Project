#!/usr/bin/env bash
# Serie completa de uso general (unos 25 minutos).
cd "$(dirname "$0")"; P=${1:-f}
for c in "01_u10 clase 10 2 90s cpu01" "01_u25 clase 25 5 90s cpu01" "01_u50 clase 50 5 120s cpu01" "01_pico50 clase 50 50 90s cpu01" "01_mixto50 mixto 50 5 120s cpu01" \
         "05_u50 clase 50 5 120s cpu05" "05_pico50 clase 50 50 90s cpu05" "05_mixto50 mixto 50 5 120s cpu05" "01_sostenida50 clase 50 5 600s cpu01"; do ./estres.sh $P$c; done
