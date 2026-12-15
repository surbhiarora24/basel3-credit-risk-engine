import os
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

out_dir = r"E:\Basel3-Credit-Risk-Quant-Engine\data\outputs"
excel_dir = r"E:\Basel3-Credit-Risk-Quant-Engine\excel"
os.makedirs(excel_dir, exist_ok=True)

tier_df = pd.read_csv(os.path.join(out_dir, "basel3_tier_summary.csv"))
tranche_df = pd.read_csv(os.path.join(out_dir, "tranche_stress_waterfall.csv"))
mrm_df = pd.read_csv(os.path.join(out_dir, "mrm_validation_report.csv"))

wb = Workbook()

# Styling definitions
header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
sub_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
green_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
red_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
bold_font = Font(name="Calibri", size=11, bold=True)
reg_font = Font(name="Calibri", size=11)
thin_border = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF")
)

# ==========================================
# TAB 1: Executive RAROC & Cutoff Model
# ==========================================
ws1 = wb.active
ws1.title = "Executive_RAROC_Model"

ws1["A1"] = "BASEL-III INSTITUTIONAL CREDIT PRICING & RAROC DECISION MODEL"
ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="1F4E78")

ws1["A3"] = "Key Model Assumptions (Dynamic Inputs)"
ws1["A3"].font = bold_font
ws1["A4"] = "Cost of Funds (%)"
ws1["B4"] = 0.045
ws1["B4"].number_format = "0.00%"
ws1["A5"] = "Operating Expense Ratio (%)"
ws1["B5"] = 0.015
ws1["B5"].number_format = "0.00%"
ws1["A6"] = "Hurdle RAROC Target (%)"
ws1["B6"] = 0.10
ws1["B6"].number_format = "0.00%"

headers1 = [
    "Risk Tier", "Loan Count", "Total EAD ($)", "Avg Int Rate",
    "Uncond PD", "Stressed PD (99.9%)", "Expected Loss ($)",
    "Basel Capital K ($)", "Net Risk-Adj Profit ($)", "RAROC (%)", "Underwriting Decision"
]

start_row = 8
for col_idx, text in enumerate(headers1, 1):
    cell = ws1.cell(row=start_row, column=col_idx, value=text)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(horizontal="center", wrap_text=True)
    cell.border = thin_border

for idx, row in tier_df.iterrows():
    r = start_row + 1 + idx
    ws1.cell(row=r, column=1, value=row["risk_tier"]).font = bold_font
    ws1.cell(row=r, column=2, value=int(row["loan_count"])).number_format = "#,##0"
    ws1.cell(row=r, column=3, value=float(row["total_ead"])).number_format = "$#,##0"
    ws1.cell(row=r, column=4, value=float(row["avg_int_rate"]) / 100.0).number_format = "0.00%"
    ws1.cell(row=r, column=5, value=float(row["avg_pd"])).number_format = "0.00%"
    ws1.cell(row=r, column=6, value=float(row["stressed_pd_999"])).number_format = "0.00%"
    ws1.cell(row=r, column=7, value=float(row["expected_loss"])).number_format = "$#,##0"
    ws1.cell(row=r, column=8, value=float(row["basel_capital_req"])).number_format = "$#,##0"

    # Live Excel Formula: Net Profit = EAD * (IntRate - CostOfFunds - OpEx) - ExpectedLoss
    profit_cell = ws1.cell(row=r, column=9, value=f"=C{r}*(D{r}-$B$4-$B$5)-G{r}")
    profit_cell.number_format = "$#,##0"

    # Live Excel Formula: RAROC = Net Profit / Basel Capital K
    raroc_cell = ws1.cell(row=r, column=10, value=f"=I{r}/H{r}")
    raroc_cell.number_format = "0.00%"

    # Live Excel Formula: Approve if RAROC >= Hurdle Target
    dec_cell = ws1.cell(row=r, column=11, value=f'=IF(J{r}>=$B$6, "APPROVE", "REJECT / REPRICE")')
    dec_cell.alignment = Alignment(horizontal="center")
    dec_cell.font = bold_font

    for c in range(1, 12):
        ws1.cell(row=r, column=c).border = thin_border

tot_row = start_row + 1 + len(tier_df)
ws1.cell(row=tot_row, column=1, value="TOTAL PORTFOLIO").font = bold_font
ws1.cell(row=tot_row, column=2, value=f"=SUM(B{start_row+1}:B{tot_row-1})").number_format = "#,##0"
ws1.cell(row=tot_row, column=3, value=f"=SUM(C{start_row+1}:C{tot_row-1})").number_format = "$#,##0"
ws1.cell(row=tot_row, column=7, value=f"=SUM(G{start_row+1}:G{tot_row-1})").number_format = "$#,##0"
ws1.cell(row=tot_row, column=8, value=f"=SUM(H{start_row+1}:H{tot_row-1})").number_format = "$#,##0"
ws1.cell(row=tot_row, column=9, value=f"=SUM(I{start_row+1}:I{tot_row-1})").number_format = "$#,##0"
ws1.cell(row=tot_row, column=10, value=f"=I{tot_row}/H{tot_row}").number_format = "0.00%"
for c in range(1, 12):
    ws1.cell(row=tot_row, column=c).fill = sub_fill
    ws1.cell(row=tot_row, column=c).font = bold_font
    ws1.cell(row=tot_row, column=c).border = thin_border

# ==========================================
# TAB 2: Two-Way RAROC Sensitivity Matrix
# ==========================================
ws2 = wb.create_sheet(title="TwoWay_Sensitivity_Matrix")
ws2["A1"] = "TWO-WAY SENSITIVITY: PORTFOLIO RAROC (PD MULTIPLIER VS. LGD ASSUMPTION)"
ws2["A1"].font = Font(name="Calibri", size=13, bold=True, color="1F4E78")

ws2["A3"] = "Base Total EAD ($)"
ws2["B3"] = "=Executive_RAROC_Model!C15"
ws2["B3"].number_format = "$#,##0"

ws2["A4"] = "Base Weighted Avg PD"
ws2["B4"] = 0.2198
ws2["B4"].number_format = "0.00%"

ws2["A5"] = "Base Avg Yield (Net of Funding & OpEx)"
ws2["B5"] = 0.072
ws2["B5"].number_format = "0.00%"

ws2["A6"] = "Base Basel Capital ($)"
ws2["B6"] = "=Executive_RAROC_Model!H15"
ws2["B6"].number_format = "$#,##0"

ws2["B8"] = "LGD Stress Scenarios ->"
ws2["B8"].font = bold_font
lgd_vals = [0.35, 0.45, 0.55, 0.65, 0.75]
pd_mults = [0.80, 1.00, 1.25, 1.50, 1.80]

ws2.cell(row=9, column=1, value="PD Stress Multiplier").fill = header_fill
ws2.cell(row=9, column=1).font = header_font

for j, lgd in enumerate(lgd_vals, 2):
    cell = ws2.cell(row=9, column=j, value=lgd)
    cell.fill = header_fill
    cell.font = header_font
    cell.number_format = "0%"
    cell.alignment = Alignment(horizontal="center")

for i, mult in enumerate(pd_mults, 10):
    m_cell = ws2.cell(row=i, column=1, value=mult)
    m_cell.font = bold_font
    m_cell.number_format = '0.00"x"'
    m_cell.fill = sub_fill
    m_cell.border = thin_border
    for j in range(2, 7):
        col_let = get_column_letter(j)
        # Live formula calculating Portfolio RAROC under stressed PD and LGD
        f_cell = ws2.cell(row=i, column=j, value=f"=($B$3*($B$5 - ($B$4*$A{i}*{col_let}$9)))/$B$6")
        f_cell.number_format = "0.00%"
        f_cell.border = thin_border
        if mult <= 1.0 and lgd_vals[j-2] <= 0.55:
            f_cell.fill = green_fill
        elif mult >= 1.5 or lgd_vals[j-2] >= 0.65:
            f_cell.fill = red_fill

# ==========================================
# TAB 3: Securitization Waterfall & MRM
# ==========================================
ws3 = wb.create_sheet(title="Tranche_Waterfall_MRM")
ws3["A1"] = "STRUCTURED FINANCE TRANCHE WATERFALL (5,000 MONTE CARLO SIMULATIONS)"
ws3["A1"].font = Font(name="Calibri", size=13, bold=True, color="1F4E78")

t_headers = ["Tranche", "Allocation ($)", "Expected Loss (%)", "99% VaR Loss (%)", "Impairment Prob (%)"]
for c_idx, h in enumerate(t_headers, 1):
    cell = ws3.cell(row=3, column=c_idx, value=h)
    cell.fill = header_fill
    cell.font = header_font
    cell.border = thin_border

for idx, row in tranche_df.iterrows():
    r = 4 + idx
    ws3.cell(row=r, column=1, value=row["tranche"]).font = bold_font
    ws3.cell(row=r, column=2, value=float(row["allocation_usd"])).number_format = "$#,##0"
    ws3.cell(row=r, column=3, value=float(row["expected_loss_pct"]) / 100.0).number_format = "0.00%"
    ws3.cell(row=r, column=4, value=float(row["var_99_loss_pct"]) / 100.0).number_format = "0.00%"
    ws3.cell(row=r, column=5, value=float(row["impairment_prob_pct"]) / 100.0).number_format = "0.00%"
    for c in range(1, 6):
        ws3.cell(row=r, column=c).border = thin_border

ws3["A9"] = "MODEL RISK MANAGEMENT (MRM) VALIDATION SCORECARD"
ws3["A9"].font = Font(name="Calibri", size=13, bold=True, color="1F4E78")

m_headers = ["OOS AUROC", "Gini Coefficient", "KS Statistic", "PSI Drift", "Regulatory Status"]
for c_idx, h in enumerate(m_headers, 1):
    cell = ws3.cell(row=11, column=c_idx, value=h)
    cell.fill = header_fill
    cell.font = header_font
    cell.border = thin_border

m_row = mrm_df.iloc[0]
ws3.cell(row=12, column=1, value=float(m_row["oos_auroc"])).number_format = "0.0000"
ws3.cell(row=12, column=2, value=float(m_row["gini_coefficient"])).number_format = "0.0000"
ws3.cell(row=12, column=3, value=float(m_row["ks_statistic"])).number_format = "0.0000"
ws3.cell(row=12, column=4, value=float(m_row["psi_drift"])).number_format = "0.0000"
ws3.cell(row=12, column=5, value=m_row["psi_status"]).font = bold_font
for c in range(1, 6):
    ws3.cell(row=12, column=c).border = thin_border

for sheet in [ws1, ws2, ws3]:
    for col in sheet.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=12)
        sheet.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 5, 28)

excel_path = os.path.join(excel_dir, "basel3_pricing_model.xlsx")
wb.save(excel_path)
print(f"Saved Excel model at: {excel_path}")