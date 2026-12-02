# ⚗️ Synthetic Data Forge

[Français] | [English](README.md)

Synthetic Data Forge génère des datasets synthétiques qui respectent un contrat de données : types de colonnes, bornes min/max, bornes de longueur, motifs nommés (email, uuid, téléphone, code postal, dates ISO, URL), valeurs autorisées, unicité et clés primaires, seuils de nullité, contraintes référentielles et règles métier conditionnelles. Le contrat peut être chargé en YAML/JSON ou inféré depuis un CSV d’exemple, et le dataset généré est revalidé contre son propre contrat.

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit 1.44+](https://img.shields.io/badge/Streamlit-1.44%2B-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![pandas 2.2+](https://img.shields.io/badge/pandas-2.2%2B-150458?style=flat&logo=pandas&logoColor=white)
![NumPy 1.26+](https://img.shields.io/badge/NumPy-1.26%2B-013243?style=flat&logo=numpy&logoColor=white)
![PyYAML 6.0.2+](https://img.shields.io/badge/PyYAML-6.0.2%2B-CB171E?style=flat&logo=yaml&logoColor=white)
![charset-normalizer 3.3.2+](https://img.shields.io/badge/charset--normalizer-3.3.2%2B-4B8BBE?style=flat)
![pytest 8.0+](https://img.shields.io/badge/pytest-8.0%2B-0A9EDC?style=flat&logo=pytest&logoColor=white)
![pytest-cov 5.0+](https://img.shields.io/badge/pytest--cov-5.0%2B-0A9EDC?style=flat&logo=pytest&logoColor=white)

![aperçu](assets/screenshots/aperçu.png)

## Fonctionnalités

- Chargement d’un contrat en YAML ou JSON (détection automatique), ou inférence depuis un CSV d’exemple (types, bornes, motifs, valeurs autorisées, unicité, seuils de nullité).
- Génération d’un dataset synthétique sous graine respectant chaque règle du contrat :
  - entiers et flottants dans [minimum, maximum], dates dans les bornes ISO,
  - motifs nommés (emails, UUID, téléphones E.164, codes postaux français, URL),
  - colonnes catégorielles tirées dans allowed_values,
  - colonnes uniques / clés primaires,
  - taux de nuls jusqu’au seuil de chaque colonne,
  - contraintes référentielles échantillonnées dans la liste de référence,
  - règles métier conditionnelles appliquées après génération.
- Reproductible par conception : la même graine produit toujours le même dataset.
- Revalidation du dataset généré contre son contrat d’origine (mêmes sémantiques de règles que data-contract-studio, y compris la comparaison en timestamps pour les bornes de dates et l’avertissement sur les motifs inconnus plutôt qu’un littéral silencieux).
- Export du CSV synthétique, du dataset JSON et du contrat YAML.
- Interface commutable entre français et anglais.

## Démo en ligne

Tester l'application en ligne :

<p align="left">
  <a href="https://synthetic-data-forge.streamlit.app/" target="_blank">
    <img src="https://img.shields.io/badge/Ouvrir_Streamlit_Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Ouvrir Streamlit Cloud" />
  </a>
</p>

## Lancer en local

```bash
git clone https://github.com/maxin-dac/synthetic-data-forge.git
cd synthetic-data-forge
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Docker

```bash
docker build -t synthetic-data-forge .
docker run -p 8501:8501 synthetic-data-forge
```

## Fonctionnement

- L’inférence de contrat détecte le type logique de chaque colonne, puis les motifs de contenu priment sur la supposition de faible cardinalité (4 emails distincts restent des emails).
- La génération se répartit par type et contrainte ; les règles non supportées ne sont jamais violées silencieusement : le générateur avertit (ex. colonne d’entiers uniques dont l’intervalle [min, max] ne peut contenir le nombre de lignes demandé) et la validation rapporte honnêtement les violations résiduelles.
- La validation reflète les sémantiques de data-contract-studio : requis/seuils de nullité, contrôles de type, unicité, bornes (dates comparées en timestamps, jamais en float), longueurs, motifs nommés (motif inconnu -> avertissement et saut), valeurs autorisées, contraintes référentielles et règles métier conditionnelles.

## Données et limites

- La génération se fait entièrement en mémoire ; rien n’est envoyé nulle part.
- Les distributions sont uniformes par conception : le forge garantit la conformité au contrat, pas le réalisme statistique. Utilisez un profil de csv-profiler pour des besoins sensibles aux distributions.
- Les regex personnalisées (hors bibliothèque de motifs nommés) ne peuvent pas être générées : le forge avertit et retombe sur des chaînes simples.

## Structure du projet

```
app.py                  # point d'entrée + ROUTES
core/
  contract_loader.py    # chargement YAML/JSON + inférence depuis un exemple
  generator.py          # génération sous graine respectant le contrat
  validation.py         # validation contre le contrat
  io.py                 # lecture CSV (détection encodage/séparateur)
ui/                     # thème, navigation, composants
i18n/                   # catalogues FR/EN
tests/                  # tests unitaires
```

## Licence

MIT - voir [LICENSE](LICENSE).

## Auteur

Maxime NDACLEU - Data Analyst & BI

![GitHub](https://img.shields.io/badge/GitHub-maxin--dac-181717?style=flat&logo=github&logoColor=white)
![LinkedIn](https://img.shields.io/badge/LinkedIn-maximendacleu-0A66C2?style=flat&logo=linkedin&logoColor=white)
