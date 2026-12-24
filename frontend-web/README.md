# AirPredict, interface Web (Personne C)

Dashboard React + Vite branché sur l'API FastAPI du projet.

```powershell
# 1. Backend, depuis AirPredict/ (Docker Desktop lancé)
docker compose up -d

# 2. Interface, depuis AirPredict/frontend-web/
npm install
npm run dev        # http://localhost:5173
```

- `npm test` : tests des seuils, des dates et des erreurs API. `npm run build` : version de production dans `dist/`.
- Autre adresse d'API : copier `.env.example` en `.env`, modifier `VITE_API_URL`, relancer `npm run dev`.
- Backend éteint pendant la soutenance : « Voir la démo enregistrée » charge les réponses réelles copiées de `demo_secours/`, avec un badge « Mode démo ».
- L'intro se passe avec « Passer l'intro » ou Échap, et se rejoue en cliquant sur le logo.
- Les métriques et l’état de l’API sont dans la page « À propos du modèle » (`#modele`).
- Valeur de contrôle avec le Mobile : **150,33 µg/m³**.

## Alertes SMS

Les SMS partent via un compte d'essai Infobip (gratuit, nombre de SMS limité, numéros vérifiés seulement). Configuration : suivre `AirPredict/.env.example`, puis `docker compose up -d`.
Un SMS part à l'inscription si l'air prévu est mauvais (dès « moyen » pour les profils asthmatique, sportif et parent), et au démarrage de l'API pour chaque abonné pas encore prévenu de la prévision en cours.
