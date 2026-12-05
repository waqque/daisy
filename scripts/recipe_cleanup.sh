#!/bin/bash

HOST="http://localhost:8080"

# Список рецептов до удаления
echo "Рецепты до удаления:"
RECIPES_BEFORE=$(curl -s -X 'GET' \
  "$HOST/api/entities/recipes" \
  -H 'accept: application/json')
echo "$RECIPES_BEFORE"
echo ""

NOMENCLATURE_ID="${1:-$(echo "$RECIPES_BEFORE" | python -c "import sys, json; rows = json.load(sys.stdin.buffer)[0]['rows']; print([r['nomenclature']['id'] for r in rows if r['nomenclature']['name'] == 'Соль'][0])")}"

sleep 2

# Удаление номенклатуры
echo "Удаление номенклатуры $NOMENCLATURE_ID:"
curl -X 'DELETE' \
  "$HOST/api/entities/nomenclatures/$NOMENCLATURE_ID" \
  -H 'accept: application/json'
echo ""

sleep 2

# Повторное получение списка рецептов
echo "Рецепты после удаления:"
curl -X 'GET' \
  "$HOST/api/entities/recipes" \
  -H 'accept: application/json'
echo ""

sleep 1

# Логи
echo "Логи:"
curl -X 'GET' \
  "$HOST/api/logs" \
  -H 'accept: application/json'
echo ""
