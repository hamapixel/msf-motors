# MSF MOTORS

Gestion commerciale spécialisée motos, pièces détachées et accessoires.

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
git switch feature/p01-foundation-login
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
