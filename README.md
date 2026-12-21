# MSF MOTORS

Gestion commerciale spécialisée motos, pièces détachées et accessoires.

## P03 — Approvisionnements et réceptions (branche feature/p03-procurement-receptions)

Le nouveau menu **Approvisionnements** est accessible aux propriétaires et aux administrateurs de boutique.

- Provenances : dépôt **Sogoniko** ou fournisseur extérieur (sans magasinier, sans inventaire séparé du dépôt).
- Création de **bons de commande multiligne**, avec quantité, prix d'achat et numéro de document.
- **Aucune entrée au moment de la commande** : le stock n'augmente qu'à la validation d'un bon de livraison/réception.
- Réceptions **partielles** possibles, jusqu'à la quantité commandée. Même numéro de bon refusé deux fois.
- Opération atomique avec verrouillage des produits et journalisation des mouvements. Contrôle des numéros de châssis pour les motos suivies individuellement.
- Suivi des **achats fournisseurs**, paiements initiaux complets/partiels et solde restant dû. Un transfert Sogoniko ne crée pas de dette fournisseur.
- **Import Excel (.xlsx) et CSV** dans le formulaire de bon : aperçu des lignes, erreurs par ligne, aucune modification de stock lors de l'import.
- Recherche d'articles, ajout de fournisseur, interface responsive, consultation des bons et impression A4 de la commande.
- La régularisation ultérieure des dettes et les règlements complémentaires sont prévus dans le module Finances.

Exemple de fichier CSV UTF-8 (séparateur `;`) :

```csv
Produit;Quantité;Prix achat
Jakarta 110;30;350000
Pneu;10;5000
```

Les produits doivent **déjà exister** dans le catalogue GM, identifiés par leur nom exact ou leur référence unique ; les lignes ambiguës ou inconnues sont rejetées dans l'aperçu. Les numéros de châssis individuels sont saisis à la réception, si le suivi est activé.

### Tester P03 sous Windows (dans un dossier déjà cloné)

```powershell
git fetch origin
git switch --track origin/feature/p03-procurement-receptions
docker compose up -d --build
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test
docker compose exec frontend npm run test
docker compose exec frontend npm run build
```

Docker applique les migrations sans supprimer les données P01/P02. **Ne pas relancer `bootstrap`** sur une base déjà initialisée. La branche P03 reste en PR de validation : ne pas la fusionner avant les tests locaux.

## P02 — Produits & Stock (branche feature/p02-products-stock)

- Catalogue sécurisé pour **motos, pièces détachées et accessoires** : champs adaptés selon catégorie.
- Formulaire responsive avec marques/modèles, référence, conditionnement/unité, prix en FCFA et seuil d'alerte.
- Gestion du **stock initial uniquement à la création**, avec journal de mouvement ; une modification de fiche ne peut jamais changer la quantité.
- Numéros de châssis facultatifs pour les motos : unicité et quantité contrôlées.
- Liste paginée (10 par page), recherche instantanée, filtres, détail, historique des entrées initiales.
- Vendeur : consultation seulement ; propriétaire et administrateur de la boutique : création et modification.
- Séparation stricte des boutiques en API, avec validation Django, tests métier et contrôle CSRF.
- En P03, les bons de réception du dépôt Sogoniko et les achats fournisseurs alimenteront ces mêmes stocks (sans double comptage).

**À noter** : P02 permet de saisir des quantités d'ouverture pour un inventaire initial. Ce n'est pas un module d'approvisionnement, de facturation ou de POS ; ceux-ci seront livrés progressivement. Ne modifiez jamais le stock via SQL ou le champ de la fiche produit.

Pour vérifier cette branche localement depuis un dossier déjà cloné :

```powershell
git fetch origin
git switch --track origin/feature/p02-products-stock
docker compose up -d --build
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
docker compose exec frontend npm run test
docker compose exec frontend npm run build
```

La commande `docker compose up -d --build` exécute automatiquement les migrations Django au démarrage du backend. La base et le compte propriétaire existants sont conservés : **ne relancez pas `bootstrap`**.

## P01 — Fondation + Connexion premium

- Backend **Django 6.1.4**, Django REST Framework, PostgreSQL 17.
- Frontend **React + TypeScript + Vite**.
- Login en **une colonne** avec illustration SVG de moto et animation légère.
- Connexion via sessions Django, protection CSRF, cookies HttpOnly, protection élémentaire contre les tentatives répétées.
- Rôles : propriétaire, administrateur de boutique, vendeur.
- Boutique initiale **GM**. Sogoniko sera une source d'approvisionnement en P03, pas un stock séparé.
- Dashboard responsive avec modules explicitement indiqués comme « à venir ».
- Thèmes clair/sombre, responsive mobile/PC, tests et vérifications CI.

## Démarrer sous Windows PowerShell

Prérequis : Docker Desktop lancé.

```powershell
git clone https://github.com/hamapixel/msf-motors.git
cd msf-motors
Copy-Item .env.example .env
```

**Important :** ouvrir le fichier `.env` et remplacer `DJANGO_SECRET_KEY` ainsi que `POSTGRES_PASSWORD` par des secrets uniques et longs. Pour générer un secret :

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up -d --build
docker compose exec backend python manage.py bootstrap --username admin
```

La commande `bootstrap` demande un mot de passe fort de manière interactive, puis crée l'organisation MSF MOTORS, la boutique GM et le propriétaire.

Ouvrir :

- Interface : http://localhost:8060
- Test de santé API : http://localhost:8061/api/health/

## Tests

```powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test
docker compose exec frontend npm run test
docker compose exec frontend npm run build
```

## Structure

- `backend/config` : configuration Django.
- `backend/core` : organisation, boutique, rôles et authentification.
- `frontend/src` : connexion, tableau de bord et thème.
- `frontend/public/motorcycle.svg` : illustration SVG originale.

## Sécurité et limites

Cette version est une **fondation de développement**, pas encore un système de vente en production.

- Le limiteur de connexions utilise le cache mémoire Django en développement. En production, utiliser un cache partagé (ex. Redis) ou un dispositif centralisé résistant aux accès concurrents et configurer HTTPS.
- Le serveur Django `runserver` et Vite sont réservés au développement : utiliser Gunicorn + frontal HTTP en production.
- Le mode `DJANGO_SECURE_COOKIES=1` et les domaines autorisés doivent être configurés sur le serveur HTTPS.
- Les modules POS, Produits, Stock, Approvisionnements, Devis et Inventaires seront implémentés dans les phases suivantes.
- Les sessions utilisateurs sont isolées par leurs appartenances aux boutiques au niveau des endpoints existants. Chaque futur endpoint métier devra systématiquement vérifier l'organisation, la boutique et les permissions.

## Phases suivantes

P02 Produits · P03 Entrées/Achats/Approvisionnements · P04 POS · P05 Devis/Proformas · P06 Inventaires · P07 Finances · P08 Rapports · P09 Finalisation
