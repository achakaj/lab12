<!-- fichier produit par scripts/maintainability.sh smoke le 2026-12-14 08:46 UTC -->
| Critere | Spring Boot | Express.js | Laravel |
|---|---:|---:|---:|
| Lignes de code applicatif (non vides) | 294 | 146 | 182 |
| Lignes Dockerfile et configuration serveur | 20 | 13 | 101 |
| Dependances embarquees (jars, paquets npm, paquets composer) | 58 | 74 | 77 |
| Taille de l'image, contenu compresse (Mo, docker image inspect) | 126 | 64 | 69 |
| Taille de l'image sur disque (docker image ls) | 400MB | 254MB | 284MB |
| Build sans cache (s) | non mesure | non mesure | non mesure |
| Demarrage jusqu'a healthy, mediane (s, mode smoke) | 258 | 12 | 20 |
