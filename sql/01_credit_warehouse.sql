CREATE TABLE IF NOT EXISTS loan_portfolio (
    loan_id             VARCHAR(30) PRIMARY KEY,
    issue_date          DATE,
    issue_year          INT,
    issue_quarter       VARCHAR(10),
    loan_amnt           NUMERIC(12, 2),
    funded_amnt         NUMERIC(12, 2),
    term_months         INT,
    int_rate            NUMERIC(6, 4),
    installment         NUMERIC(10, 2),
    grade               VARCHAR(5),
    sub_grade           VARCHAR(5),
    emp_length_years    NUMERIC(4, 1),
    home_ownership      VARCHAR(20),
    annual_inc          NUMERIC(14, 2),
    verification_status VARCHAR(30),
    purpose             VARCHAR(50),
    addr_state          VARCHAR(10),
    dti                 NUMERIC(8, 2),
    delinq_2yrs         INT,
    fico_score          INT,
    revol_bal           NUMERIC(14, 2),
    revol_util          NUMERIC(6, 2),
    total_rec_prncp     NUMERIC(12, 2),
    total_rec_int       NUMERIC(12, 2),
    recoveries          NUMERIC(12, 2),
    loan_status         VARCHAR(30),
    default_flag        INT
);

WITH cohort_summary AS (
    SELECT 
        issue_year,
        grade,
        COUNT(*) AS total_loans,
        SUM(loan_amnt) AS total_exposure_ead,
        SUM(default_flag) AS defaulted_loans,
        SUM(CASE WHEN default_flag = 1 THEN (loan_amnt - total_rec_prncp - recoveries) ELSE 0 END) AS net_principal_loss
    FROM loan_portfolio
    GROUP BY issue_year, grade
)
SELECT 
    issue_year,
    grade,
    total_loans,
    ROUND(total_exposure_ead / 1000000.0, 2) AS exposure_millions,
    ROUND(100.0 * defaulted_loans / NULLIF(total_loans, 0), 2) AS observed_pd_pct,
    ROUND(100.0 * net_principal_loss / NULLIF(total_exposure_ead, 0), 2) AS portfolio_loss_rate_pct
FROM cohort_summary
ORDER BY issue_year, grade;

SELECT 
    grade,
    COUNT(*) AS loan_count,
    ROUND(AVG(int_rate), 2) AS avg_interest_rate_pct,
    ROUND(100.0 * SUM(default_flag) / COUNT(*), 2) AS actual_default_rate_pct,
    ROUND(
        100.0 * (SUM(total_rec_int) - SUM(CASE WHEN default_flag = 1 THEN (loan_amnt - total_rec_prncp - recoveries) ELSE 0 END)) 
        / NULLIF(SUM(loan_amnt), 0), 2
    ) AS net_realized_return_pct
FROM loan_portfolio
GROUP BY grade
ORDER BY grade;

WITH borrower_risk_buckets AS (
    SELECT 
        loan_id,
        grade,
        dti,
        revol_util,
        loan_amnt,
        default_flag,
        NTILE(5) OVER (PARTITION BY grade ORDER BY (COALESCE(dti, 0) * 0.6 + COALESCE(revol_util, 0) * 0.4) DESC) AS stress_quintile
    FROM loan_portfolio
)
SELECT 
    grade,
    stress_quintile,
    COUNT(*) AS borrowers,
    ROUND(AVG(dti), 2) AS avg_dti,
    ROUND(AVG(revol_util), 2) AS avg_revol_util,
    ROUND(100.0 * SUM(default_flag) / COUNT(*), 2) AS default_rate_pct
FROM borrower_risk_buckets
GROUP BY grade, stress_quintile
ORDER BY grade, stress_quintile;