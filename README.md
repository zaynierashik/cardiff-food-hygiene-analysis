# Cardiff Food Hygiene Analysis

This project explores food hygiene ratings for businesses in Cardiff. It includes notebooks for inspecting and preparing the source dataset, and a Streamlit dashboard for exploring ratings and inspection trends.

## Data inspection and preprocessing

The inspection notebook, `notebooks/data_inspection.ipynb`, checks the dataset structure, summary statistics, missing values, duplicates, rating categories, and inspection score availability.

The preprocessing notebook, `notebooks/data_preprocessing.ipynb`, prepares `data/raw/data.csv` for analysis. It removes low-value columns, converts dates and numeric fields, trims text, and adds helper fields for ratings, scores, and coordinates. Missing coordinates and inspection scores are retained rather than filled with guessed values. The cleaned dataset is saved to `data/processed/preprocessed_data.csv`.

## Run the notebooks

1. From the project root, create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install the project dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Open the notebooks in VS Code with the Jupyter extension, and select the project's `.venv` Python environment as the notebook kernel.
4. Run `data_inspection.ipynb`, then run `data_preprocessing.ipynb`. The notebooks expect their working directory to be the `notebooks/` folder.

## Run the Streamlit app

After preprocessing has created `data/processed/preprocessed_data.csv`, run this from the project root:

```bash
streamlit run app.py
```

The dashboard includes an overview, inspection trends, business type analysis, inspection score analysis, and a business explorer.