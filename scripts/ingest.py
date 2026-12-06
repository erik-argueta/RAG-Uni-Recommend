from university_recommender.ingestions import run_ingestion

if __name__ == "__main__":
    run_ingestion()
    print("Ingestion complete -> wrote to data/processed/catalog_records.json")