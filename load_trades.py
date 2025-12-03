import pandas as pd
import psycopg2
import os

# To install psycopg2, use: pip install psycopg2-binary

def clean_val(val):
    """Helper function to return None for NaN values."""
    return None if pd.isna(val) else val

try:
    # --- Configuration ---
    # Database credentials for local setup without a password
    DB_NAME = "tastytrades"
    DB_USER = "daeron"
    DB_HOST = "localhost"

    # Load CSV with the detailed columns. Make sure the filename matches your file.
    df = pd.read_csv("tastytrade_transactions_history_x5WV39975_250728_to_250804.csv")
    print(f"Loaded {len(df)} rows from CSV")
    # Print the columns found in the CSV to help with debugging
    print(f"Columns found in CSV: {df.columns.tolist()}")

    # A dictionary to map the expected column names to the target names.
    # The keys in this dictionary must match the names in your CSV file exactly.
    # I have updated 'Price' and 'Call/Put' to match your file.
    column_mapping = {
        'Date': 'trade_date',
        'Underlying Symbol': 'underlying_symbol',
        'Total': 'pl_total',
        'Action': 'action',
        'Quantity': 'quantity',
        'Average Price': 'price',
        'Commissions': 'commission',
        'Symbol': 'full_symbol',
        'Expiration Date': 'expiration_date',
        'Strike Price': 'strike_price',
        'Call or Put': 'option_type'
    }

    # Check for missing columns before renaming to provide a more specific error
    missing_columns = [col for col in column_mapping.keys() if col not in df.columns]
    if missing_columns:
        raise KeyError(f"The following columns were not found in your CSV file: {missing_columns}. Please check your CSV file's headers to ensure they match.")

    # Rename and select columns to be inserted into the database.
    df = df.rename(columns=column_mapping)

    # Only keep the relevant columns for the database
    df = df[['trade_date', 'underlying_symbol', 'pl_total', 'action', 'quantity', 'price',
             'commission', 'full_symbol', 'expiration_date', 'strike_price', 'option_type']]

    # Convert date and numeric types, coercing errors to NaT/NaN
    df['trade_date'] = pd.to_datetime(df['trade_date'], errors='coerce')
    df['expiration_date'] = pd.to_datetime(df['expiration_date'], errors='coerce')
    df['pl_total'] = pd.to_numeric(df['pl_total'], errors='coerce')
    df['quantity'] = pd.to_numeric(df['quantity'], errors='coerce')
    df['price'] = pd.to_numeric(df['price'], errors='coerce')
    df['commission'] = pd.to_numeric(df['commission'], errors='coerce')
    df['strike_price'] = pd.to_numeric(df['strike_price'], errors='coerce')

    # Drop missing or invalid data in the core columns
    df.dropna(subset=['trade_date', 'underlying_symbol', 'pl_total'], inplace=True)

    # Connect to PostgreSQL without a password.
    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST
    )
    cur = conn.cursor()
    print("Database connected")

    # Drop the table and recreate it to ensure the new columns are present.
    # This is the key step to fix your KeyError in app.py.
    cur.execute("DROP TABLE IF EXISTS tastytrades")
    cur.execute("""
        CREATE TABLE tastytrades (
            trade_date DATE,
            underlying_symbol VARCHAR(255),
            pl_total NUMERIC,
            action VARCHAR(255),
            quantity NUMERIC,
            price NUMERIC,
            commission NUMERIC,
            full_symbol VARCHAR(255),
            expiration_date DATE,
            strike_price NUMERIC,
            option_type VARCHAR(50)
        )
    """)

    inserted = 0
    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO tastytrades (trade_date, underlying_symbol, pl_total, action, quantity, price, commission, full_symbol, expiration_date, strike_price, option_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            clean_val(row['trade_date']),
            clean_val(row['underlying_symbol']),
            clean_val(row['pl_total']),
            clean_val(row['action']),
            clean_val(row['quantity']),
            clean_val(row['price']),
            clean_val(row['commission']),
            clean_val(row['full_symbol']),
            clean_val(row['expiration_date']),
            clean_val(row['strike_price']),
            clean_val(row['option_type']),
        ))
        inserted += 1

    conn.commit()
    print(f"✅ Inserted {inserted} rows successfully")

except Exception as e:
    print("❌ Error:", e)
    # Rollback changes if an error occurs to keep the database consistent.
    if 'conn' in locals() and conn:
        conn.rollback()

finally:
    try:
        cur.close()
        conn.close()
        print("Database connection closed")
    except NameError:
        # This will handle the case where conn was never created.
        pass
