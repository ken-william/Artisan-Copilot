# Guide de Prise en Main Client — Artisan-Copilot

Ce guide est destiné au dirigeant (**Bruno**) et aux commerciaux des **Ateliers Michel** pour utiliser l'application au quotidien, adapter les règles RGE/TVA sans compétence technique et connecter leur propre espace **Airtable**.

---

## 1. Accès rapide à la solution

- **Application web** : https://artisan-copilot.vercel.app/
- **Vérifier que tout est prêt** : en bas de la barre latérale gauche, le voyant vert **« Copilote connecté »** confirme que le serveur d'atelier répond *(si l'instance gratuite Render était en veille, patienter 30 à 50 secondes au premier chargement puis rafraîchir)*.

---

## 2. Parcours quotidien en 6 écrans

| Écran | Pour qui ? | À quoi sert-il concrètement ? |
| :--- | :--- | :--- |
| **1. Accueil** | Bruno | Vue immédiate sur le CA signé (`157 238 €`), les 30 devis à relancer, les `+97 h` de dépassement de pose, le graphique annuel (avec case *Afficher le prévisionnel*) et les 28 urgences du jour. La barre de recherche en haut répond à toute question TVA/accord en citant la règle officielle. |
| **2. Mes devis** | Commerciaux & Bruno | **Atelier Pré-Devis** : coller les notes de visite terrain → l'outil extrait le chantier, bloque les consignes suspectes, applique la bonne TVA **ligne par ligne** (`5,5 %` vs `10 %` vs `20 %`), vérifie la marge (`≥ 38 %`) et signale tout article sur-mesure à métrer. Onglet **Dossiers devis** pour retrouver et filtrer les 95 dossiers. |
| **3. Chantiers & poses** | Chefs d'équipe & Bruno | Comparer heures prévues et réalisées (`109` chantiers), filtrer les `42` chantiers en dépassement et rechercher par client, commune ou équipe. |
| **4. Tarifs & factures** | Achats & Bruno | Repérer les dérives de prix sur factures fournisseurs (ex. `+9,8 %` et `+251,59 € HT` sur la facture `FA5369`), voir l'impact ligne par ligne sur la marge cible et surveiller la date d'échéance des 5 accords-cadres (`Millet` expiré, autres à renégocier sous 30 jours). |
| **5. Règles & transparence** | Bruno | **Simulateur TVA/RGE**, **Éditeur graphique OKF** (modifier règles, seuils, accords et produits sans coder) et **Mode expert Neo4j/Cypher**. |
| **6. Paramètres & aide** | Bruno / Admin | Connecter son compte **Airtable**, ajuster les hypothèses de trajet/marge atelier, configurer une clé Gemini/Neo4j et accéder au manuel & à la documentation API. |

---

## 3. Faire un pré-devis en moins de 90 secondes

1. Cliquez sur **`+ Nouveau devis`** depuis l'Accueil (ou **Mes devis → Atelier Pré-Devis**).
2. Collez vos notes de visite *(ou testez un des 3 scénarios pré-remplis, comme `SCI Tilleuls (Mixte)`)* puis cliquez sur **Analyser le relevé**.
3. Ajustez au besoin la commune, l'âge du logement (`> 2 ans` ou `< 2 ans`), les majorations (`Dépose totale +25 %`, `Sans ascenseur +15 %`, `Hyper-centre +10 %`) et les quantités.
4. Vérifiez les alertes bloquantes ou avertissements dans le panneau **Synthèse** à droite, cochez **Validation humaine requise (Bruno)**, puis :
   - Cliquez sur **Imprimer / PDF** *(onglet `Aperçu client`)* pour générer le document client ;
   - Ou cliquez sur **Airtable** pour pousser le pré-devis et ses lignes dans votre base Airtable.

---

## 4. Modifier une règle RGE, un accord ou un tarif sans coder

1. Ouvrez **Règles & transparence** dans le menu de gauche.
2. Cliquez sur **`Éditer & gouverner`** *(ou sur le petit crayon à côté d'une règle / d'un accord)*.
3. Choisissez l'onglet souhaité :
   - **Règles RGE & TVA** : modifiez par exemple un seuil `Uw`, un taux de TVA ou une majoration de pose (ou créez `+ Nouvelle règle`).
   - **Accords fournisseurs** : activez ou prolongez un accord expiré (ex. `Millet Portes & Fenêtres`), ajustez sa remise (`%`) et sa date de fin.
   - **Catalogue produits** : ajustez prix d'achat, coefficient, temps de pose ou performance thermique.
4. Cliquez sur **Enregistrer & recharger le graphe** : le simulateur juste au-dessus et les nouveaux calculs de pré-devis prennent immédiatement la modification en compte.

---

## 5. Connecter son propre compte Airtable (en 3 étapes)

Par défaut (sans clé), le bouton **Airtable** des pré-devis fonctionne en **mode aperçu (dry-run)** : il affiche exactement les données prêtes à être envoyées sans rien modifier. Pour activer la synchronisation réelle sur votre propre espace Airtable :

1. **Créer votre jeton Airtable (Personal Access Token)** :
   - Rendez-vous sur https://airtable.com/create/tokens
   - Donnez-lui un nom *(ex. `Artisan-Copilot Atelier`)* et cochez les 4 permissions suivantes :
     - `data.records:read`
     - `data.records:write`
     - `schema.bases:read`
     - `schema.bases:write` *(nécessaire uniquement si vous voulez que l'application crée les tables automatiquement pour vous)*
   - Sélectionnez votre base de travail dans **Access** puis copiez le jeton commençant par `pat...`.
2. **Enregistrer et tester dans l'application** :
   - Allez dans **Paramètres & aide → Connecteur Airtable**.
   - Collez votre jeton `pat...`, puis cliquez sur **Tester la connexion**.
   - Cliquez sur la base souhaitée dans la liste *Bases accessibles* (son identifiant `app...` se remplit automatiquement).
3. **Créer les tables et synchroniser** :
   - Cliquez sur **Initialiser les tables** : les tables `Devis Copilote` et `Lignes de devis` sont créées avec toutes leurs colonnes typées *(si votre jeton n'a pas `schema.bases:write`, créez simplement une table `Devis Copilote` dans Airtable)*.
   - Cliquez sur **Envoyer un devis test** ou utilisez le bouton **Airtable** directement dans **Mes devis**.

> [!NOTE]
> Pour conserver vos clés API et modifications de fiches OKF de façon permanente sur l'hébergement cloud Render après redémarrage, reportez vos clés (`AIRTABLE_API_KEY`, `GOOGLE_API_KEY`, `NEO4J_PASSWORD`) dans **Render → Environment** et versionnez vos fiches `data/okf/*.md` sur GitHub.
