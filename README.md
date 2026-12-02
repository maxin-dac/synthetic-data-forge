# ⚗️ Synthetic Data Forge

English | [Français](README.fr.md)

Synthetic Data Forge generates synthetic datasets that respect a data contract: column types, min/max bounds, length bounds, named patterns (email, uuid, phone, postal code, ISO dates, URL), allowed values, uniqueness and primary keys, null thresholds, referential constraints and conditional-required business rules. The contract can be loaded from YAML/JSON or inferred from a sample CSV, and the generated dataset is re-validated against its own contract.

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white)
![Streamlit 1.44+](https://img.shields.io/badge/Streamlit-1.44%2B-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![pandas 2.2+](https://img.shields.io/badge/pandas-2.2%2B-150458?style=flat&logo=pandas&logoColor=white)
![NumPy 1.26+](https://img.shields.io/badge/NumPy-1.26%2B-013243?style=flat&logo=numpy&logoColor=white)
![PyYAML 6.0.2+](https://img.shields.io/badge/PyYAML-6.0.2%2B-CB171E?style=flat&logo=yaml&logoColor=white)
![charset-normalizer 3.3.2+](https://img.shields.io/badge/charset--normalizer-3.3.2%2B-4B8BBE?style=flat)
![pytest 8.0+](https://img.shields.io/badge/pytest-8.0%2B-0A9EDC?style=flat&logo=pytest&logoColor=white)
![pytest-cov 5.0+](https://img.shields.io/badge/pytest--cov-5.0%2B-0A9EDC?style=flat&logo=pytest&logoColor=white)

![overview](assets/screenshots/overview.png)

## Capabilities

- Load a contract from YAML or JSON text (auto-detected), or infer it from a sample CSV (types, bounds, patterns, allowed values, uniqueness, null thresholds).
- Generate a seeded synthetic dataset honoring every contract rule:
  - integers and floats within [minimum, maximum], dates within ISO bounds,
  - named patterns (emails, UUIDs, E.164 phones, French postal codes, URLs),
  - categorical columns drawn from allowed_values,
  - unique / primary-key columns,
  - null rates up to each column threshold,
  - referential constraints sampled from the reference list,
  - conditional-required business rules applied post-generation.
- Reproducible by design: the same seed always produces the same dataset.
- Re-validate the generated dataset against its source contract (same rule semantics as data-contract-studio, including timestamp comparison for date bounds and the unknown-pattern warning instead of a silent literal).
- Export the synthetic CSV, the dataset JSON and the contract YAML.
- Switch the interface between French and English.

## Live demo

Try the app online:

<p align="left">
  <a href="https://synthetic-data-forge.streamlit.app/" target="_blank">
    <img src="https://img.shields.io/badge/Open_Streamlit_Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Open Streamlit Cloud" />
  </a>
</p>

## Run locally

```bash
git clone https://github.com/maxin-dac/synthetic-data-forge.git
cd synthetic-data-forge
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Docker

```bash
docker build -t synthetic-data-forge .
docker run -p 8501:8501 synthetic-data-forge
```

## How it works

- Contract inference detects the logical type of each column, then content patterns win over the low-cardinality guess (4 distinct emails are still emails).
- Generation dispatches per type and constraint; unsupported rules are never silently violated: the generator warns (e.g. a unique integer column whose [min, max] range cannot hold the requested rows) and validation reports the residual violations honestly.
- Validation mirrors data-contract-studio semantics: required/null thresholds, type checks, uniqueness, ranges (dates compared as timestamps, never float-parsed), lengths, named patterns (unknown patterns warn and skip), allowed values, referential constraints and conditional-required business rules.

## Data handling and limitations

- Generation happens entirely in memory; nothing is uploaded anywhere.
- Distributions are uniform by design: the forge guarantees contract compliance, not statistical realism. Use a profile from csv-profiler for distribution-aware needs.
- Custom regex patterns (outside the named pattern library) cannot be generated: the forge warns and falls back to plain strings.

## Project structure

```
app.py                  # entry point + ROUTES
core/
  contract_loader.py    # YAML/JSON loading + contract inference from a sample
  generator.py          # seeded generation honoring the contract
  validation.py         # validation against the contract
  io.py                 # CSV reading (encoding/delimiter detection)
ui/                     # theme, nav, components
i18n/                   # FR/EN catalogs
tests/                  # unit tests
```

## License

MIT - see [LICENSE](LICENSE).

## Author

Maxime NDACLEU - Data Analyst & BI

![GitHub](https://img.shields.io/badge/GitHub-maxin--dac-181717?style=flat&logo=github&logoColor=white)
![LinkedIn](https://img.shields.io/badge/LinkedIn-maximendacleu-0A66C2?style=flat&logo=linkedin&logoColor=white)
