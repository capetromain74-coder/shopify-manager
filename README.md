# KP SHOES - Plateforme de Gestion Shopify V9

## Architecture Modulaire

Le monolithe de 5456 lignes a ete decoupe en modules thematiques.

### Structure
- **app.py** - Point d entree Flask (factory pattern + blueprints)
- **config.py** - Configuration centralisee (env vars, constantes)
- **services/** - Logique metier (shopify, goat, seo, images, blog, research)
- **routes/** - Endpoints API (blueprints Flask)
- **data/** - Donnees statiques (descriptions, SEO collections, mappings)
- **templates/** - HTML separe du Python

## Changements vs V8

### Securite
- SSL active sur toutes les requetes Shopify (plus de CERT_NONE)
- Cles GOAT en variables d environnement
- Bare except remplaces par except specifiques
- threading.Lock sur les variables globales

### Architecture
- 5456 lignes -> ~20 fichiers modulaires
- HTML extrait dans /templates/
- Factory pattern Flask
- Blueprints par domaine

### Fiabilite
- Cache collections avec TTL (5 min, configurable)
- Gestion d erreurs HTTP specifique
- Logging structure

## Installation

### Connexion depuis un navigateur

La page `/connexion` remplace la boîte HTTP Basic lorsque les variables
suivantes sont configurées dans **Environment** sur Render :

- `APP_USERNAME` : identifiant opérateur (par défaut : `Rom`).
- `APP_PASSWORD` : nouveau mot de passe aléatoire et unique, au moins 24
  caractères.
- `APP_SESSION_SECRET` : secret aléatoire distinct, au moins 32 caractères.
  Générer une nouvelle valeur côté opérateur (p. ex. `openssl rand -hex 32`).
- `APP_ORIGIN` : origine HTTPS sans barre finale, si elle diffère de
  `RENDER_EXTERNAL_URL` (fourni par Render).

Configurer uniquement dans le gestionnaire de secrets Render, jamais dans le
dépôt. Lors d’une rotation, renouveler le mot de passe et le secret de session
pour invalider les sessions précédentes. Si seul le secret de session manque,
l’accès existant reste en HTTP Basic ; sans mot de passe, le tableau de bord
reste fermé. Les routes de supervision et du cron existant ne changent pas.

Vérification en préproduction : la racine mène à `/connexion` en navigation
privée, une connexion autorisée ouvre la page Produits, un accès invité à une
API privée renvoie 401, et `/health` renvoie 200. Pour vérifier le formulaire
sans Render ni jeton Shopify : `python -m unittest -v test_manager_auth`.
