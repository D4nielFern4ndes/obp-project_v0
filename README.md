# Regroupement de commandes – préparation en entrepôt

Application web qui regroupe les commandes d’un entrepôt en **tournées de préparation** : chaque
tournée tient dans un chariot, et l’ensemble fait marcher le préparateur le moins possible.

- **Simuler** une journée de commandes et voir les tournées dessinées sur le plan de l’entrepôt.
- **Comparer** neuf méthodes de regroupement sur les mêmes commandes, ou mesurer l’effet d’un réglage
  (capacité du chariot, nombre de commandes, type de demande, parcours).
- **Explorer** le contenu d’une journée commande par commande.
- **Retrouver** tous ses calculs dans « Mes résultats » et les exporter en CSV.
- **Comprendre** le problème et les méthodes grâce au guide intégré, sans prérequis.

L’interface est en français et en anglais.

En ligne : <https://obp-project.streamlit.app/>

## Lancer l’application sur son ordinateur

Python 3.12 ou 3.14.

```bash
python -m venv .venv
# Windows
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run streamlit_app.py
# Linux / macOS
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run streamlit_app.py
```

L’application s’ouvre dans le navigateur à l’adresse <http://localhost:8501> et fonctionne sans
Internet (seules les polices de caractères sont alors remplacées par une police standard).

## Publier en ligne (Streamlit Community Cloud)

1. Placer le contenu de ce dossier à la racine d’un dépôt GitHub, **y compris le dossier caché
   `.streamlit/`** (thème et polices).
2. Sur <https://share.streamlit.io> : **Create app**, choisir le dépôt, la branche `main` et le
   fichier `streamlit_app.py`.
3. Dans **Advanced settings**, choisir la version de Python, puis **Deploy**. Chaque `git push`
   met ensuite l’application à jour.

## Méthodes disponibles

| Méthode | Principe | Temps (60 commandes) |
|---|---|---|
| Premier arrivé, premier servi | remplit le chariot dans l’ordre d’arrivée | instantané |
| Économies C&W(ii) | regroupe les commandes qui partagent le plus de chemin ; référence des gains | instantané |
| Recherche locale | améliore C&W(ii) par petites modifications | < 1 s |
| Recherche locale itérée 1 et 2 | recherche locale relancée après des perturbations aléatoires | 5–20 s |
| Recherche tabou | explore en s’interdisant de revenir en arrière | 2–10 s |
| ABHC | variante de la recherche locale guidée par des caractéristiques | 5–20 s |
| Matheuristique | recherche tabou + solveur HiGHS qui recombine les tournées vues | 10–40 s |
| Modèle exact | meilleure solution possible, jusqu’à 30 commandes | variable |

Chaque solution est contrôlée (chaque commande dans une seule tournée, aucun chariot ne déborde) et
les distances sont recalculées indépendamment de la méthode.

## Organisation du code

| Fichier / dossier | Contenu |
|---|---|
| `streamlit_app.py` | point d’entrée et menu |
| `obp/` | moteur : entrepôt et parcours (`geometry.py`), générateur d’instances (`instance.py`), méthodes (`construct.py`, `local_search.py`, `ils.py`, `tabu.py`, `abhc.py`, `matheuristic.py`, `exact.py`) |
| `webapp/` | interface : une page par fichier `page_*.py`, plus `common.py` (méthodes, scénarios, style), `charts.py` (graphiques et plan), `widgets.py` (formulaires et résultats), `importer.py` (import Excel/CSV), `picking.py` (liste de picking), `i18n.py` (français/anglais) |
| `.streamlit/config.toml` | thème, couleurs et polices |
| `test_obp.py`, `test_app.py` | tests automatiques : `python -m pytest -q` |

## Crédits

Projet CL02 – Université de Technologie de Troyes (automne 2026)
Daniel Oliveira Fernandes · Tasnim Leseur · Antonio Pereira Queiroz
