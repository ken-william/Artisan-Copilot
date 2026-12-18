# Issue #2 — Pipeline Data, SQL et Accueil (Linda)

## Audit du socle
Base de travail : develop, commit `5601ebe3`. Le front et l'API sont déjà intégrés ;
les KPI, devis, poses, factures et alertes étaient des valeurs de démonstration
dans StarterDataRepository. Le POC d'équipe `sandbox/poc-complet` sert de référence
pour la transcription des factures ; pas de régénération des fiches OKF.

## Flux
XLSX (devis, tarifs, poses) / CSV latin-1 (FEC) / six JPG (transcription contrôlée)
+ audit des PDF archivés et accords Excel → normalisation → tables SQLAlchemy
(SQLite en mémoire, reconstruit au démarrage) → DataRepository → FastAPI → React.
Pas de modification de l'agent, du graphe ou du moteur de règles.

## Contrôles sur le corpus
| Indicateur | Valeur | Définition |
|---|---:|---|
| Lignes devis renseignées | 98 | avant dédoublonnage |
| Devis uniques | 95 | trois répétitions D26, D2026-034, D39 ; trois lignes vides écartées |
| Devis signés | 30 | signé / signe / ok |
| En attente | 30 | envoyé, relancé, en attente |
| Taux de signature | 31,6 % | signés / tous dossiers uniques |
| CA signé HT | 157 238 € | devis signés, mois d'émission |
| Pipeline HT non signé | 210 450 € | devis en attente, mois d'émission ; pas une prévision certaine |
| CA facturé HT | 408 199,30 € | crédit - débit du compte 706000, mois d'écriture ; pas un encaissement |
| Planning | 109 poses | 92 renseignées en heures réelles, 17 non clôturées |
| Heures prévues / réelles | 908 / 1 005 h | sur 92 poses clôturées |
| Ecart net / poses dépassées | +97 h / 42 | somme réelle - prévue ; nombre de lignes positives |
| Grand livre | 219 écritures | pas de correction comptable automatique |
| Tarifs Bruno | 8 | références canoniques |
| Factures / lignes | 6 / 19 | transcription des JPG vérifiée avec Tesseract |
| Marge produit estimée | 36,5 % | moyenne simple des marges par ligne facture ; pas marge nette atelier |
| Alertes | 28 | 17 écarts achat > 1 %, 4 doublons/suspects, 3 PDF (2 attestations et 1 pose), 2 agrégats compta, 1 pose, 1 accord expiré |

**Écart avec l'issue :** le chiffre 98 correspond aux lignes renseignées,
pas aux devis uniques. Aucun ajustement artificiel pour faire correspondre les chiffres.
Les pièces FEC ne sont pas reliées de manière fiable aux numéros de devis ; les séries
signé/facturé sont donc comparées par mois, sans prétendre rapprocher facture et devis individuellement.

## Validation
```bash
cd backend
pip install -r requirements.txt
python -m app.etl.ingest
pytest tests -v
cd ../frontend
npm ci
npm run build
```
Le nettoyage a été exécuté sur les fichiers du kit (empreintes des blobs GitHub identiques)
et les 6 scans ont été contrôlés par OCR. La compilation syntaxique Python a réussi.
Les tests SQLAlchemy/FastAPI et le build Vite sont à rejouer dans la CI : dépendances
indisponibles dans l'environnement de préparation. Tests ajoutés dans
`backend/tests/test_data_pipeline.py`.

## Limites explicites
- Les six JPG sont transcrits (provenance dans chaque ligne) : pas d'OCR automatisé de nouveaux scans.
- Pas de rapprochement certain entre devis et FEC, pas de calcul d'encaissement.
- TVA inconnue et marge devis non calculable restent nulles ; pas d'invention.
- Une alerte d'attestation est créée seulement si le PDF indique explicitement l'absence.
- Aucune mise à jour des fichiers sources ou du graphe ; le modèle SQL est un snapshot de lecture.
- Sans corpus, le mode démonstration est indiqué dans l'Accueil ; les valeurs ne sont pas des KPI réels.
