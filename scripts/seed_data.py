"""Seed StockMaster with realistic offline enterprise sample datasets."""

from stockmaster.db.seed import seed_sample_data


def main() -> None:
    """Populate sample categories, brands, suppliers, customers, products, and orders."""
    seed_sample_data()
    print("StockMaster sample dataset seeded successfully.")


if __name__ == "__main__":
    main()
