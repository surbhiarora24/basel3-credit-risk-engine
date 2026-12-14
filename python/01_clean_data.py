import pandas as pd
import numpy as np

raw_path = r"E:\Downloads\archive\appl_accepted_20072019Q3.csv"
output_path = r"E:\Basel3-Credit-Risk-Quant-Engine\data\loans_clean.csv"

cols = [
    'id', 'issue_d', 'loan_amnt', 'funded_amnt', 'term', 'int_rate',
    'installment', 'grade', 'sub_grade', 'emp_length', 'home_ownership',
    'annual_inc', 'verification_status', 'purpose', 'addr_state', 'dti',
    'delinq_2yrs', 'fico_range_low', 'fico_range_high', 'revol_bal',
    'revol_util', 'total_rec_prncp', 'total_rec_int', 'recoveries', 'loan_status'
]

chunks = []
for chunk in pd.read_csv(raw_path, usecols=lambda c: c in cols, chunksize=100000, low_memory=False):
    chunk = chunk[chunk['loan_status'].isin(['Fully Paid', 'Charged Off'])]
    chunks.append(chunk)

df = pd.concat(chunks, ignore_index=True)

if len(df) > 250000:
    df = df.tail(250000).copy()

df['loan_id'] = df['id'].astype(str)
df['issue_date'] = pd.to_datetime(df['issue_d'], format='%b-%Y', errors='coerce')
df = df.dropna(subset=['issue_date', 'loan_amnt', 'int_rate', 'grade'])

df['issue_year'] = df['issue_date'].dt.year
df['issue_quarter'] = df['issue_date'].dt.to_period('Q').astype(str)
df['term_months'] = df['term'].astype(str).str.extract(r'(\d+)').astype(float).fillna(36).astype(int)

for col in ['int_rate', 'revol_util']:
    if df[col].dtype == object:
        df[col] = df[col].astype(str).str.replace('%', '', regex=False).astype(float)

df['emp_length_years'] = (
    df['emp_length'].astype(str)
    .str.replace('10+ years', '10', regex=False)
    .str.replace('< 1 year', '0.5', regex=False)
    .str.extract(r'(\d+\.?\d*)')[0]
    .astype(float)
    .fillna(0)
)

if 'fico_range_low' in df.columns and 'fico_range_high' in df.columns:
    df['fico_score'] = ((df['fico_range_low'] + df['fico_range_high']) / 2).fillna(680).astype(int)
else:
    df['fico_score'] = 680

df['default_flag'] = (df['loan_status'] == 'Charged Off').astype(int)

df['dti'] = df['dti'].clip(lower=0, upper=100).fillna(df['dti'].median())
df['revol_util'] = df['revol_util'].clip(lower=0, upper=150).fillna(df['revol_util'].median())
df['delinq_2yrs'] = df['delinq_2yrs'].fillna(0).astype(int)
df['annual_inc'] = df['annual_inc'].fillna(df['annual_inc'].median())

final_cols = [
    'loan_id', 'issue_date', 'issue_year', 'issue_quarter', 'loan_amnt', 'funded_amnt',
    'term_months', 'int_rate', 'installment', 'grade', 'sub_grade', 'emp_length_years',
    'home_ownership', 'annual_inc', 'verification_status', 'purpose', 'addr_state',
    'dti', 'delinq_2yrs', 'fico_score', 'revol_bal', 'revol_util',
    'total_rec_prncp', 'total_rec_int', 'recoveries', 'loan_status', 'default_flag'
]

df_final = df[final_cols].drop_duplicates(subset=['loan_id'])
df_final.to_csv(output_path, index=False)

print(f"Rows: {len(df_final)} | Default Rate: {df_final['default_flag'].mean()*100:.2f}%")