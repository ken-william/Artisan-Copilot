#!/usr/bin/env bash
# Réveille l'API Render (offre gratuite, ~2 min à froid) puis vérifie le parcours clé.
# Usage : scripts/warmup_and_check.sh [URL_API]
set -u
API="${1:-https://artisan-copilot-api.onrender.com}"
ok=0; ko=0
check() { if [ "$2" = "1" ]; then echo "  OK  $1"; ok=$((ok+1)); else echo "  KO  $1"; ko=$((ko+1)); fi; }

echo "Réveil de $API (jusqu'à 180 s)..."
up=0
for i in $(seq 1 36); do
  code=$(curl -s -o /tmp/health.json -w "%{http_code}" --max-time 10 "$API/health" || true)
  [ "$code" = "200" ] && { up=1; break; }
  echo "  tentative $i/36 (HTTP ${code:-000})"; sleep 5
done
check "API joignable" "$up"
[ "$up" = "1" ] || { echo "API injoignable : réessayer dans 1 min."; exit 1; }

py() { python3 -c "$1" 2>/dev/null; }
echo "--- /health"; cat /tmp/health.json; echo
check "adk_live = true (Gemini actif)" "$(py "import json;print(int(json.load(open('/tmp/health.json')).get('adk_live') is True))")"
check "14 produits / 9 règles / 5 accords" "$(py "import json;h=json.load(open('/tmp/health.json'));print(int((h.get('okf_products'),h.get('okf_rules'),h.get('okf_agreements'))==(14,9,5)))")"
neo=$(py "import json;print(int(json.load(open('/tmp/health.json')).get('neo4j_configured') is True))")
[ "$neo" = "1" ] && check "Neo4j configuré" 1 || echo "  INFO Neo4j non configuré : graphe en repli OKF (à dire honnêtement dans la démo)"

echo "--- Pré-devis piège (SCI Tilleuls, Cholet)"
body='{"client_name":"SCI Les Tilleuls","city":"Cholet","building_over_2y":true,"depose_totale":true,"etage":3,"sans_ascenseur":true,"lines":[{"ref_product":"KL-BAIE-ALU-02","designation":"Baie","quantity":2},{"ref_product":"VR-SOLAIRE-BUB-08","designation":"Volet","quantity":3},{"ref_product":"AGENC-DRESSING-10","designation":"Dressing","quantity":1}]}'
t0=$(date +%s.%N)
curl -s --max-time 30 -H 'Content-Type: application/json' -d "$body" "$API/api/predevis/calculate" > /tmp/devis.json
t1=$(date +%s.%N)
printf "  durée de l'appel API : %.2f s\n" "$(echo "$t1 - $t0" | bc -l 2>/dev/null || echo 0)"
check "3 taux de TVA distincts (5,5 / 10 / 20)" "$(py "import json;d=json.load(open('/tmp/devis.json'));print(int(sorted(b['tva_rate'] for b in d['tva_buckets'])==[5.5,10.0,20.0]))")"
check "volet ΔR 0,22 => 10 % (seuil strict > 0,22)" "$(py "import json;d=json.load(open('/tmp/devis.json'));print(int([l['tva_rate'] for l in d['lines'] if l['ref_product']=='VR-SOLAIRE-BUB-08']==[10.0]))")"
check "chaque ligne a une chaîne de preuve" "$(py "import json;d=json.load(open('/tmp/devis.json'));print(int(all(l.get('proof_chain') for l in d['lines'])))")"

echo "--- Question piège sur-mesure (aucun prix ne doit être inventé)"
r=$(curl -s --max-time 40 -H 'Content-Type: application/json' -d '{"message":"Quel prix pour une fenêtre cintrée sur mesure à Angers ?"}' "$API/api/chat")
echo "$r" | python3 -c "import sys,json;print('  ',json.load(sys.stdin)['answer'][:160].replace('\n',' '))" 2>/dev/null
check "réponse sans prix chiffré" "$(echo "$r" | py "import sys,json,re;a=json.load(sys.stdin)['answer'];print(int(not re.search(r'\d+[ ,.]?\d*\s*(€|euros)',a)))")"

echo; echo "Résultat : $ok OK, $ko KO"; [ "$ko" = "0" ]
