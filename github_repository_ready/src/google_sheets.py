import csv
import os
from pathlib import Path

import gspread
from dotenv import load_dotenv
from google.oauth2.service_account import Credentials


load_dotenv()

SHEET_NAME = "AI Intelligence Pipeline"


def upload_to_google_sheets(csv_file, worksheet_name):

    credentials_file = os.getenv(
        "GOOGLE_SERVICE_ACCOUNT_FILE"
    )

    if not credentials_file:
        raise ValueError(
            "GOOGLE_SERVICE_ACCOUNT_FILE is missing from .env"
        )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]

    credentials = Credentials.from_service_account_file(
        credentials_file,
        scopes=scopes,
    )

    client = gspread.authorize(credentials)

    spreadsheet = client.open(SHEET_NAME)

    # Get worksheet
    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
    except gspread.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(
            title=worksheet_name,
            rows=2000,
            cols=20
        )

    csv_path = Path(csv_file)

    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        return

    with csv_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        reader = csv.reader(file)
        rows = list(reader)

    if not rows:
        print(f"CSV is empty: {csv_path}")
        return

    worksheet.clear()

    worksheet.update(
        range_name="A1",
        values=rows,
    )

    print(
        f"Uploaded {len(rows) - 1} records "
        f"to '{worksheet_name}'"
    )


if __name__ == "__main__":

    # Research Papers
    upload_to_google_sheets(
        "data/output/research_papers.csv",
        "Research Papers",
    )

    # Startups
    upload_to_google_sheets(
        "data/output/startup_products_final.csv",
        "Startups",
    )
    # Products
    upload_to_google_sheets(
        "data/output/products.csv",
        "Products",
    )
    
    upload_to_google_sheets(
        "data/output/jobs.csv",
        "Jobs",
    )

    upload_to_google_sheets(
        "data/output/news.csv",
        "News",
    )

    upload_to_google_sheets(
        "data/output/entity_mapping_log.csv",
        "Entity Mapping Log",
    )

    print()
    print("Google Sheets upload completed.")