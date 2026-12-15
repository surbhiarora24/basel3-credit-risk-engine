import os
import numpy as np
import pandas as pd
from scipy.stats import norm, ks_2samp
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

data_path = r"E:\Basel3-Credit-Risk-Quant-Engine\data\loans_clean.csv"
out_dir = r"E:\Basel3-Credit-Risk-Quant-Engine\data\outputs"
os.makedirs(out_dir, exist_ok=True)

df = pd.read_csv(data_path)

df['loan_to_income'] = (df['loan_amnt'] / df['annual_inc'].replace(0, np.nan)).clip(0, 2).fillna(0.25)

features = ['fico_score', 'dti', 'int_rate', 'revol_util', 'loan_to_income', 'delinq_2yrs']

def compute_woe_iv(data, feature, target, bins=5):
    temp = data[[feature, target]].copy()
    if temp[feature].nunique() > bins:
        temp['bin'] = pd.qcut(temp[feature], q=bins, duplicates='drop')
    else:
        temp['bin'] = temp[feature]

    grouped = temp.groupby('bin', observed=False)[target].agg(['count', 'sum'])
    grouped.columns = ['total', 'bad']
    grouped['good'] = grouped['total'] - grouped['bad']

    total_good = max(grouped['good'].sum(), 1)
    total_bad = max(grouped['bad'].sum(), 1)

    grouped['dist_good'] = (grouped['good'] / total_good).replace(0, 0.0001)
    grouped['dist_bad'] = (grouped['bad'] / total_bad).replace(0, 0.0001)
    grouped['woe'] = np.log(grouped['dist_good'] / grouped['dist_bad'])
    grouped['iv'] = (grouped['dist_good'] - grouped['dist_bad']) * grouped['woe']

    iv_total = grouped['iv'].sum()
    woe_map = grouped['woe'].to_dict()
    mapped_series = temp['bin'].map(woe_map).astype(float).fillna(0)
    return mapped_series, iv_total, grouped.reset_index()

iv_records = []
woe_df = pd.DataFrame(index=df.index)

for col in features:
    woe_series, iv_val, _ = compute_woe_iv(df, col, 'default_flag', bins=5)
    woe_df[f"{col}_woe"] = woe_series
    iv_records.append({'feature': col, 'information_value': round(iv_val, 4)})

iv_summary = pd.DataFrame(iv_records).sort_values(by='information_value', ascending=False)
iv_summary.to_csv(os.path.join(out_dir, "iv_feature_ranking.csv"), index=False)

train_mask = df['issue_year'] < df['issue_year'].max()
if train_mask.sum() < 1000 or (~train_mask).sum() < 1000:
    split_idx = int(len(df) * 0.75)
    train_mask = pd.Series([True] * split_idx + [False] * (len(df) - split_idx), index=df.index)

X_train, y_train = woe_df[train_mask], df.loc[train_mask, 'default_flag']
X_test, y_test = woe_df[~train_mask], df.loc[~train_mask, 'default_flag']

model = LogisticRegression(max_iter=500)
model.fit(X_train, y_train)

df['pd_pred'] = np.clip(model.predict_proba(woe_df)[:, 1], 0.001, 0.999)
df['credit_score_internal'] = (850 - 350 * df['pd_pred']).round(0).astype(int)

bins_tier = [0, 0.06, 0.12, 0.20, 0.30, 0.45, 1.0]
labels_tier = ['AAA (Prime)', 'AA (Low Risk)', 'A (Moderate)', 'BBB (Sub-Prime)', 'BB (High Risk)', 'D (Distressed)']
df['risk_tier'] = pd.cut(df['pd_pred'], bins=bins_tier, labels=labels_tier)

# MRM Validation: AUROC, Gini, KS, PSI
auc_test = roc_auc_score(y_test, df.loc[~train_mask, 'pd_pred'])
gini_test = 2 * auc_test - 1

test_df = df[~train_mask]
ks_stat, _ = ks_2samp(
    test_df[test_df['default_flag'] == 1]['pd_pred'],
    test_df[test_df['default_flag'] == 0]['pd_pred']
)

def calculate_psi(expected, actual, buckets=10):
    breakpoints = np.linspace(0, 100, buckets + 1)
    exp_percents = np.percentile(expected, breakpoints)
    exp_counts = np.histogram(expected, bins=exp_percents)[0] / len(expected)
    act_counts = np.histogram(actual, bins=exp_percents)[0] / len(actual)
    exp_counts = np.clip(exp_counts, 0.0001, 1)
    act_counts = np.clip(act_counts, 0.0001, 1)
    return np.sum((act_counts - exp_counts) * np.log(act_counts / exp_counts))

psi_val = calculate_psi(df.loc[train_mask, 'pd_pred'], df.loc[~train_mask, 'pd_pred'])

mrm_metrics = pd.DataFrame([{
    'oos_auroc': round(auc_test, 4),
    'gini_coefficient': round(gini_test, 4),
    'ks_statistic': round(ks_stat, 4),
    'psi_drift': round(psi_val, 4),
    'psi_status': 'Stable (<0.10)' if psi_val < 0.10 else ('Monitor (0.10-0.25)' if psi_val < 0.25 else 'Retrain Required (>0.25)')
}])
mrm_metrics.to_csv(os.path.join(out_dir, "mrm_validation_report.csv"), index=False)

# Basel-III Vasicek Single-Factor Capital Model
df['ead'] = df['loan_amnt']
observed_losses = df[df['default_flag'] == 1]
avg_lgd = np.clip(
    1.0 - ((observed_losses['total_rec_prncp'] + observed_losses['recoveries']) / observed_losses['loan_amnt'].replace(0, np.nan)).mean(),
    0.25, 0.85
)
df['lgd'] = round(avg_lgd, 4)

# Basel-III Retail Asset Correlation (rho) & 99.9% Stressed PD
rho = 0.03 * (1 - np.exp(-35 * df['pd_pred'])) / (1 - np.exp(-35)) + 0.16 * (1 - (1 - np.exp(-35 * df['pd_pred'])) / (1 - np.exp(-35)))
z_999 = norm.ppf(0.999)
df['pd_stressed_999'] = norm.cdf((norm.ppf(df['pd_pred']) + np.sqrt(rho) * z_999) / np.sqrt(1 - rho))

df['expected_loss'] = df['pd_pred'] * df['lgd'] * df['ead']
df['basel_capital_k'] = (df['pd_stressed_999'] * df['lgd'] - df['pd_pred'] * df['lgd']) * df['ead']

tier_summary = df.groupby('risk_tier', observed=False).agg(
    loan_count=('loan_id', 'count'),
    total_ead=('ead', 'sum'),
    avg_int_rate=('int_rate', 'mean'),
    avg_pd=('pd_pred', 'mean'),
    stressed_pd_999=('pd_stressed_999', 'mean'),
    expected_loss=('expected_loss', 'sum'),
    basel_capital_req=('basel_capital_k', 'sum')
).reset_index()

tier_summary['gross_interest_income'] = tier_summary['total_ead'] * (tier_summary['avg_int_rate'] / 100.0)
tier_summary['net_risk_adj_profit'] = tier_summary['gross_interest_income'] - tier_summary['expected_loss']
tier_summary['raroc_pct'] = (tier_summary['net_risk_adj_profit'] / tier_summary['basel_capital_req'].replace(0, np.nan)) * 100.0
tier_summary.to_csv(os.path.join(out_dir, "basel3_tier_summary.csv"), index=False)

# 5,000-Run Monte Carlo Securitization Tranche Waterfall (Senior 75%, Mezz 15%, Equity 10%)
np.random.seed(42)
n_sims = 5000
total_pool = df['ead'].sum()
senior_cap = 0.75 * total_pool
mezz_cap = 0.15 * total_pool
equity_cap = 0.10 * total_pool

sys_factors = np.random.normal(0, 1, n_sims)
mean_pd = df['pd_pred'].mean()
mean_rho = rho.mean()

sim_pds = norm.cdf((norm.ppf(mean_pd) + np.sqrt(mean_rho) * sys_factors) / np.sqrt(1 - mean_rho))
sim_losses = sim_pds * avg_lgd * total_pool

equity_loss = np.minimum(sim_losses, equity_cap)
rem_after_eq = np.maximum(sim_losses - equity_cap, 0)
mezz_loss = np.minimum(rem_after_eq, mezz_cap)
rem_after_mezz = np.maximum(rem_after_eq - mezz_cap, 0)
senior_loss = np.minimum(rem_after_mezz, senior_cap)

tranche_report = pd.DataFrame([
    {
        'tranche': 'Senior (AAA - 75%)',
        'allocation_usd': round(senior_cap, 2),
        'expected_loss_pct': round((senior_loss.mean() / senior_cap) * 100, 4),
        'var_99_loss_pct': round((np.percentile(senior_loss, 99) / senior_cap) * 100, 4),
        'impairment_prob_pct': round((senior_loss > 0).mean() * 100, 2)
    },
    {
        'tranche': 'Mezzanine (BBB - 15%)',
        'allocation_usd': round(mezz_cap, 2),
        'expected_loss_pct': round((mezz_loss.mean() / mezz_cap) * 100, 4),
        'var_99_loss_pct': round((np.percentile(mezz_loss, 99) / mezz_cap) * 100, 4),
        'impairment_prob_pct': round((mezz_loss > 0).mean() * 100, 2)
    },
    {
        'tranche': 'Equity / First-Loss (10%)',
        'allocation_usd': round(equity_cap, 2),
        'expected_loss_pct': round((equity_loss.mean() / equity_cap) * 100, 4),
        'var_99_loss_pct': round((np.percentile(equity_loss, 99) / equity_cap) * 100, 4),
        'impairment_prob_pct': round((equity_loss > 0).mean() * 100, 2)
    }
])
tranche_report.to_csv(os.path.join(out_dir, "tranche_stress_waterfall.csv"), index=False)

# Export lightweight loan-level sample (50,000 rows) for Power BI dashboard
pbi_cols = [
    'loan_id', 'issue_year', 'issue_quarter', 'grade', 'risk_tier', 'purpose',
    'addr_state', 'ead', 'int_rate', 'fico_score', 'dti', 'revol_util',
    'pd_pred', 'pd_stressed_999', 'lgd', 'expected_loss', 'basel_capital_k', 'default_flag'
]
df[pbi_cols].sample(n=min(50000, len(df)), random_state=42).to_csv(
    os.path.join(out_dir, "powerbi_loan_sample.csv"), index=False
)

print("=== MRM VALIDATION ===")
print(mrm_metrics.to_string(index=False))
print("\n=== BASEL-III RISK TIER & RAROC ===")
print(tier_summary[['risk_tier', 'loan_count', 'avg_pd', 'stressed_pd_999', 'raroc_pct']].to_string(index=False))
print("\n=== MONTE CARLO TRANCHE WATERFALL (5,000 RUNS) ===")
print(tranche_report.to_string(index=False))