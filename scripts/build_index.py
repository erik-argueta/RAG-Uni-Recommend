"""
Small runner script so team can rebuild the vector database from either data/sample/ (quick testing) 
or data/prcessed (for full builds)

run usingterminal command:
uv run python scripts/build_index.py --sample

"""

import argparse
from university_recommender.config import settings
from university_recommender.embeddings import get_chroma_collection, index_directory

def main():

    parser = argparse.ArgumentParser(description="Build ChromaDB index from catalog JSONs")
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Index data/sample/ instead of data/processed/",
    )
    args = parser.parse_args()

    target_dir = (settings.data_samples_dir if args.sample else settings.data_processed_dir)
    count = index_directory(target_dir)
    collection = get_chroma_collection()

    print(f"Indexed {count} documents from {target_dir}")
    print(f"Total records in '{collection.name}': {collection.count()}")

if __name__ == "__main__":
    main()