"""Stage 7: Generate Executive_SLA_and_Margin_Workbook.xlsx from PostgreSQL views & AI exports.

Applies the unified Executive Slate & Ocean Teal palette across 5 interactive tabs:
  1. Executive_KPI_Summary   - Live KPI cards, monthly trend table + charts, RFM & NLP summaries
  2. SLA_WhatIf_Simulator    - Formula-driven sensitivity matrix (10%-50% delay reduction ROI)
  3. Seller_SLA_Lookup       - Interactive INDEX/MATCH seller lookup + 500-seller scorecard
  4. High_Risk_Action_List   - Top 150 high-risk sellers (AI #2) for operations review
  5. Anomaly_Exception_Report - Top 500 Zero-LLM anomalies (AI #3) with QA sign-off column
"""

import os
from pathlib import Path
from dotenv import load_dotenv
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
import psycopg2

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPORTS_DIR = PROJECT_ROOT / "data" / "exports"
EXCEL_OUT = PROJECT_ROOT / "excel" / "Executive_SLA_and_Margin_Workbook.xlsx"

# Executive Slate & Ocean Teal Palette
NAVY = "1E3A8A"
TEAL = "0D9488"
SLATE_DARK = "0F172A"
SLATE_MUTED = "64748B"
BG_LIGHT = "F8FAFC"
BORDER_GRAY = "CBD5E1"
WHITE = "FFFFFF"
GREEN_BG = "DCFCE7"
GREEN_TXT = "166534"
AMBER_BG = "FEF3C7"
AMBER_TXT = "92400E"
RED_BG = "FEE2E2"
RED_TXT = "991B1B"
INPUT_BG = "EFF6FF"

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_GRAY),
    right=Side(style="thin", color=BORDER_GRAY),
    top=Side(style="thin", color=BORDER_GRAY),
    bottom=Side(style="thin", color=BORDER_GRAY),
)


def fetch_pg_data() -> dict[str, pd.DataFrame]:
    load_dotenv(PROJECT_ROOT / ".env")
    conn = psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=os.getenv("PG_PORT", "5432"),
        dbname=os.getenv("PG_DB", "olist_analytics"),
        user=os.getenv("PG_USER", "postgres"),
        password=os.getenv("PG_PASSWORD", ""),
    )
    queries = {
        "monthly": """
            SELECT year_month, total_orders, delivered_orders, total_gmv,
                   avg_order_value, late_delivery_pct / 100.0 AS late_rate,
                   avg_review_score, revenue_at_risk
            FROM vw_monthly_kpis
            ORDER BY year_month;
        """,
        "rfm": """
            SELECT rfm_segment,
                   COUNT(*) AS customers,
                   ROUND(AVG(recency_days)::NUMERIC, 1) AS avg_recency_days,
                   ROUND(AVG(monetary)::NUMERIC, 2) AS avg_ltv,
                   ROUND(SUM(monetary)::NUMERIC, 2) AS total_gmv
            FROM vw_customer_rfm
            GROUP BY rfm_segment
            ORDER BY total_gmv DESC;
        """,
        "complaints": """
            SELECT r.complaint_theme,
                   COUNT(*) AS review_count,
                   ROUND(AVG(r.review_score)::NUMERIC, 2) AS avg_score,
                   ROUND(AVG(o.is_late)::NUMERIC, 4) AS actual_late_rate,
                   ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS impacted_gmv
            FROM dim_review_enriched r
            JOIN fact_orders o ON r.order_id = o.order_id
            WHERE r.has_comment = 1 AND r.review_score <= 3
            GROUP BY r.complaint_theme
            ORDER BY review_count DESC;
        """,
        "sellers": """
            SELECT seller_id, seller_state, delivered_orders, total_gmv,
                   avg_order_value, late_delivery_pct / 100.0 AS late_rate,
                   avg_prep_days, avg_review_score, high_risk_orders,
                   total_revenue_at_risk, sla_health_status
            FROM vw_seller_scorecard
            WHERE delivered_orders >= 10
            ORDER BY total_gmv DESC
            LIMIT 500;
        """,
        "baseline": """
            SELECT
                SUM(CASE WHEN is_delivered = 1 AND is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
                SUM(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
                AVG(CASE WHEN is_delivered = 1 AND is_late = 0 THEN CASE WHEN review_score = 1 THEN 1.0 ELSE 0.0 END END) AS ontime_1star,
                AVG(CASE WHEN is_delivered = 1 AND is_late = 1 THEN CASE WHEN review_score = 1 THEN 1.0 ELSE 0.0 END END) AS late_1star,
                AVG(total_order_value) AS avg_order_val
            FROM fact_orders;
        """,
    }
    data = {}
    try:
        for key, q in queries.items():
            with conn.cursor() as cur:
                cur.execute(q)
                cols = [d[0] for d in cur.description]
                data[key] = pd.DataFrame(cur.fetchall(), columns=cols)
    finally:
        conn.close()

    data["high_risk_sellers"] = pd.read_csv(EXPORTS_DIR / "high_risk_sellers_action_list.csv")
    data["anomalies"] = pd.read_csv(EXPORTS_DIR / "anomaly_exception_report.csv")
    return data


def style_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = Font(name="Segoe UI", size=15, bold=True, color=WHITE)
    c1.fill = PatternFill("solid", fgColor=NAVY)
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = Font(name="Segoe UI", size=10, italic=True, color="E2E8F0")
    c2.fill = PatternFill("solid", fgColor=TEAL)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20
    ws.views.sheetView[0].showGridLines = True


def write_styled_table(
    ws,
    df: pd.DataFrame,
    start_row: int,
    start_col: int = 1,
    headers: list[str] | None = None,
    num_formats: dict[int, str] | None = None,
    header_color: str = NAVY,
) -> int:
    cols = headers or list(df.columns)
    for j, col_name in enumerate(cols, start=start_col):
        cell = ws.cell(row=start_row, column=j, value=col_name)
        cell.font = Font(name="Segoe UI", size=10, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=header_color)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[start_row].height = 24

    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        fill = PatternFill("solid", fgColor=BG_LIGHT if i % 2 == 0 else WHITE)
        for j, val in enumerate(row, start=start_col):
            if pd.isna(val):
                val = None
            elif hasattr(val, "item"):
                val = val.item()
            elif isinstance(val, (int, float)):
                pass
            else:
                try:
                    val = float(val) if isinstance(val, (object,)) and type(val).__name__ == "Decimal" else val
                except Exception:
                    pass
            cell = ws.cell(row=i, column=j, value=val)
            cell.font = Font(name="Segoe UI", size=10, color=SLATE_DARK)
            cell.fill = fill
            cell.border = THIN_BORDER
            if num_formats and (j - start_col) in num_formats:
                cell.number_format = num_formats[j - start_col]
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
    return start_row + len(df)


def auto_fit_columns(ws, min_width: int = 12, max_width: int = 42) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        lengths = []
        for cell in col:
            if cell.row <= 2:
                continue
            val = "" if cell.value is None else str(cell.value)
            if val.startswith("="):
                lengths.append(14)
            else:
                lengths.append(len(val))
        width = max(lengths, default=min_width) + 3
        ws.column_dimensions[col_letter].width = max(min_width, min(width, max_width))


def build_tab1_executive_summary(wb: openpyxl.Workbook, data: dict[str, pd.DataFrame]) -> None:
    ws = wb.active
    ws.title = "Executive_KPI_Summary"
    style_banner(
        ws,
        "E-Commerce Delivery SLA & Customer Retention — Executive Summary",
        "Live SQL Warehouse Extract (PostgreSQL: olist_analytics) | Executive Slate & Ocean Teal Theme",
        8,
    )

    monthly = data["monthly"].copy()
    for col in ["total_gmv", "avg_order_value", "late_rate", "avg_review_score", "revenue_at_risk"]:
        monthly[col] = monthly[col].astype(float)

    # Monthly table starts at Row 9
    m_start = 9
    m_end = write_styled_table(
        ws,
        monthly,
        start_row=m_start,
        headers=[
            "Year-Month",
            "Total Orders",
            "Delivered Orders",
            "Total GMV (R$)",
            "Avg Order Value (R$)",
            "Late Delivery %",
            "Avg Review Score",
            "Revenue at SLA Risk (R$)",
        ],
        num_formats={
            1: "#,##0",
            2: "#,##0",
            3: '"R$ "#,##0',
            4: '"R$ "#,##0.00',
            5: "0.0%",
            6: "0.00",
            7: '"R$ "#,##0',
        },
    )

    # Live KPI Cards in Rows 4-6 using Excel formulas over Monthly table
    kpis = [
        ("Active Period GMV", f"=SUM(D{m_start+1}:D{m_end})", '"R$ "#,##0', NAVY),
        ("Total Orders", f"=SUM(B{m_start+1}:B{m_end})", "#,##0", NAVY),
        ("Avg Order Value", f"=AVERAGE(E{m_start+1}:E{m_end})", '"R$ "#,##0.00', TEAL),
        ("Avg Late Delivery %", f"=AVERAGE(F{m_start+1}:F{m_end})", "0.0%", RED_TXT),
        ("Avg Review Score", f"=AVERAGE(G{m_start+1}:G{m_end})", "0.00", TEAL),
        ("Total Revenue at Risk", f"=SUM(H{m_start+1}:H{m_end})", '"R$ "#,##0', RED_TXT),
    ]
    for idx, (label, formula, fmt, accent) in enumerate(kpis):
        col = idx + 1
        lbl = ws.cell(row=4, column=col, value=label)
        lbl.font = Font(name="Segoe UI", size=9, bold=True, color=SLATE_MUTED)
        lbl.fill = PatternFill("solid", fgColor=BG_LIGHT)
        lbl.alignment = Alignment(horizontal="center", vertical="center")
        lbl.border = THIN_BORDER

        val = ws.cell(row=5, column=col, value=formula)
        val.font = Font(name="Segoe UI", size=14, bold=True, color=accent)
        val.fill = PatternFill("solid", fgColor=WHITE)
        val.alignment = Alignment(horizontal="center", vertical="center")
        val.number_format = fmt
        val.border = THIN_BORDER
    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 28

    # Section title for Monthly Table
    sec = ws.cell(row=8, column=1, value="Monthly Commercial & SLA Performance (2017-01 to 2018-08)")
    sec.font = Font(name="Segoe UI", size=11, bold=True, color=SLATE_DARK)

    # Native Excel Bar Chart: Monthly GMV
    bar = BarChart()
    bar.title = "Monthly GMV Trend (R$)"
    bar.style = 10
    bar.y_axis.title = "GMV (R$)"
    bar.x_axis.title = "Month"
    bar.legend = None
    data_ref = Reference(ws, min_col=4, min_row=m_start, max_row=m_end)
    cats_ref = Reference(ws, min_col=1, min_row=m_start + 1, max_row=m_end)
    bar.add_data(data_ref, titles_from_data=True)
    bar.set_categories(cats_ref)
    bar.series[0].graphicalProperties.solidFill = NAVY
    bar.width = 18
    bar.height = 10
    ws.add_chart(bar, "J4")

    # Native Excel Line Chart: Monthly Late Delivery %
    line = LineChart()
    line.title = "Monthly Late Delivery Rate (%)"
    line.style = 10
    line.y_axis.title = "Late %"
    line.legend = None
    late_ref = Reference(ws, min_col=6, min_row=m_start, max_row=m_end)
    line.add_data(late_ref, titles_from_data=True)
    line.set_categories(cats_ref)
    line.series[0].graphicalProperties.line.solidFill = RED_TXT
    line.width = 18
    line.height = 10
    ws.add_chart(line, "J20")

    # Customer RFM Summary below Monthly Table
    rfm_row = m_end + 3
    ws.cell(row=rfm_row - 1, column=1, value="Customer RFM Segment Summary (from vw_customer_rfm)").font = Font(
        name="Segoe UI", size=11, bold=True, color=SLATE_DARK
    )
    rfm_df = data["rfm"].copy()
    for c in ["avg_recency_days", "avg_ltv", "total_gmv"]:
        rfm_df[c] = rfm_df[c].astype(float)
    rfm_end = write_styled_table(
        ws,
        rfm_df,
        start_row=rfm_row,
        headers=["RFM Segment", "Unique Customers", "Avg Recency (Days)", "Avg LTV (R$)", "Total GMV (R$)"],
        num_formats={1: "#,##0", 2: "0.0", 3: '"R$ "#,##0.00', 4: '"R$ "#,##0'},
        header_color=TEAL,
    )

    # NLP Complaint Themes Summary below RFM
    cmp_row = rfm_end + 3
    ws.cell(
        row=cmp_row - 1,
        column=1,
        value="Voice of Customer — Pretrained NLP Complaint Themes (Review Score <= 3)",
    ).font = Font(name="Segoe UI", size=11, bold=True, color=SLATE_DARK)
    cmp_df = data["complaints"].copy()
    for c in ["avg_score", "actual_late_rate", "impacted_gmv"]:
        cmp_df[c] = cmp_df[c].astype(float)
    write_styled_table(
        ws,
        cmp_df,
        start_row=cmp_row,
        headers=["NLP Complaint Theme", "Low-Score Reviews", "Avg Rating", "Actual Late %", "Impacted GMV (R$)"],
        num_formats={1: "#,##0", 2: "0.00", 3: "0.0%", 4: '"R$ "#,##0'},
        header_color=NAVY,
    )

    auto_fit_columns(ws)


def build_tab2_whatif_simulator(wb: openpyxl.Workbook, data: dict[str, pd.DataFrame]) -> None:
    ws = wb.create_sheet("SLA_WhatIf_Simulator")
    style_banner(
        ws,
        "Delivery SLA Improvement — What-If ROI & Margin Simulator",
        "Edit blue input cells to test how reducing late deliveries lowers 1-star reviews & protects repeat revenue",
        7,
    )

    base = data["baseline"].iloc[0]
    late_orders = int(base["late_orders"])
    delivered_orders = int(base["delivered_orders"])
    ontime_1star = float(base["ontime_1star"])
    late_1star = float(base["late_1star"])
    avg_order_val = float(base["avg_order_val"])

    ws.cell(row=4, column=1, value="Baseline Metrics & Editable Business Assumptions (Blue Cells)").font = Font(
        name="Segoe UI", size=11, bold=True, color=SLATE_DARK
    )

    inputs = [
        ("Delivered Orders (Baseline)", delivered_orders, "#,##0", False),
        ("Late Orders (Baseline)", late_orders, "#,##0", False),
        ("On-Time 1-Star Review Rate", ontime_1star, "0.0%", False),
        ("Late Delivery 1-Star Review Rate", late_1star, "0.0%", False),
        ("Incremental 1-Star Penalty (Late - On-Time)", "=B8-B7", "0.0%", False),
        ("Average Order Value (R$)", round(avg_order_val, 2), '"R$ "#,##0.00', True),
        ("Est. Expedite / Logistics Intervention Cost per Saved Order (R$)", 18.00, '"R$ "#,##0.00', True),
        ("Est. Customer Lifetime Value Protected per Avoided 1-Star Review (R$)", 220.00, '"R$ "#,##0.00', True),
    ]

    for idx, (label, val, fmt, editable) in enumerate(inputs, start=5):
        c_lbl = ws.cell(row=idx, column=1, value=label)
        c_lbl.font = Font(name="Segoe UI", size=10, bold=editable, color=SLATE_DARK)
        c_lbl.fill = PatternFill("solid", fgColor=BG_LIGHT)
        c_lbl.border = THIN_BORDER

        c_val = ws.cell(row=idx, column=2, value=val)
        c_val.font = Font(name="Segoe UI", size=10, bold=True, color=NAVY if editable else SLATE_DARK)
        c_val.fill = PatternFill("solid", fgColor=INPUT_BG if editable else WHITE)
        c_val.number_format = fmt
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        c_val.border = THIN_BORDER

    # Sensitivity Table (Rows 15–21)
    ws.cell(row=14, column=1, value="What-If Sensitivity Scenarios (Live Excel Formulas)").font = Font(
        name="Segoe UI", size=11, bold=True, color=SLATE_DARK
    )
    headers = [
        "Late Reduction Scenario",
        "New Late Delivery %",
        "Late Orders Prevented",
        "1-Star Reviews Avoided",
        "Protected Revenue (R$)",
        "Intervention Cost (R$)",
        "Net Business ROI (R$)",
    ]
    for j, h in enumerate(headers, start=1):
        c = ws.cell(row=15, column=j, value=h)
        c.font = Font(name="Segoe UI", size=10, bold=True, color=WHITE)
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = THIN_BORDER
    ws.row_dimensions[15].height = 26

    scenarios = [0.10, 0.20, 0.30, 0.40, 0.50]
    for idx, pct in enumerate(scenarios, start=16):
        fill = PatternFill("solid", fgColor=BG_LIGHT if idx % 2 == 0 else WHITE)
        row_formulas = [
            (pct, "0%"),
            (f"=($B$6*(1-A{idx}))/$B$5", "0.00%"),
            (f"=ROUND($B$6*A{idx}, 0)", "#,##0"),
            (f"=ROUND(C{idx}*$B$9, 0)", "#,##0"),
            (f"=D{idx}*$B$12", '"R$ "#,##0'),
            (f"=C{idx}*$B$11", '"R$ "#,##0'),
            (f"=E{idx}-F{idx}", '"R$ "#,##0'),
        ]
        for j, (fval, fmt) in enumerate(row_formulas, start=1):
            cell = ws.cell(row=idx, column=j, value=fval)
            cell.font = Font(
                name="Segoe UI",
                size=10,
                bold=(j in (1, 7)),
                color=GREEN_TXT if j == 7 else SLATE_DARK,
            )
            cell.fill = fill
            cell.number_format = fmt
            cell.alignment = Alignment(horizontal="right", vertical="center")
            cell.border = THIN_BORDER

    # Native Bar Chart for Net ROI across scenarios
    chart = BarChart()
    chart.title = "Projected Net ROI by Late-Delivery Reduction Scenario (R$)"
    chart.style = 10
    chart.y_axis.title = "Net ROI (R$)"
    chart.legend = None
    data_ref = Reference(ws, min_col=7, min_row=15, max_row=20)
    cats_ref = Reference(ws, min_col=1, min_row=16, max_row=20)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.series[0].graphicalProperties.solidFill = TEAL
    chart.width = 18
    chart.height = 10
    ws.add_chart(chart, "A23")

    auto_fit_columns(ws)
    ws.column_dimensions["A"].width = 48


def build_tab3_seller_lookup(wb: openpyxl.Workbook, data: dict[str, pd.DataFrame]) -> None:
    ws = wb.create_sheet("Seller_SLA_Lookup")
    style_banner(
        ws,
        "Interactive Seller SLA Scorecard & Dynamic Lookup",
        "Paste any Seller ID into cell B5 to retrieve live SLA KPIs via INDEX/MATCH (top 500 sellers, min 10 orders)",
        11,
    )

    sellers = data["sellers"].copy()
    for c in ["total_gmv", "avg_order_value", "late_rate", "avg_prep_days", "avg_review_score", "total_revenue_at_risk"]:
        sellers[c] = sellers[c].astype(float)

    t_start = 10
    t_end = write_styled_table(
        ws,
        sellers,
        start_row=t_start,
        headers=[
            "Seller ID",
            "State",
            "Delivered Orders",
            "Total GMV (R$)",
            "Avg Order Value (R$)",
            "Late Delivery %",
            "Avg Prep Days",
            "Avg Review Score",
            "High-Risk Orders",
            "Revenue at Risk (R$)",
            "SLA Health Status",
        ],
        num_formats={
            2: "#,##0",
            3: '"R$ "#,##0',
            4: '"R$ "#,##0.00',
            5: "0.0%",
            6: "0.00",
            7: "0.00",
            8: "#,##0",
            9: '"R$ "#,##0',
        },
    )

    # Interactive Lookup Box (Rows 4–7)
    ws.cell(row=4, column=1, value="Seller ID Lookup (Edit B5):").font = Font(
        name="Segoe UI", size=10, bold=True, color=SLATE_DARK
    )
    sample_seller = str(sellers.iloc[0]["seller_id"])
    inp = ws.cell(row=5, column=2, value=sample_seller)
    inp.font = Font(name="Segoe UI", size=10, bold=True, color=NAVY)
    inp.fill = PatternFill("solid", fgColor=INPUT_BG)
    inp.border = THIN_BORDER
    ws.cell(row=5, column=1, value="Selected Seller ID").font = Font(name="Segoe UI", size=10, bold=True)

    lookup_fields = [
        ("State", 2, "@"),
        ("Delivered Orders", 3, "#,##0"),
        ("Total GMV", 4, '"R$ "#,##0'),
        ("Late Delivery %", 6, "0.0%"),
        ("Avg Review Score", 8, "0.00"),
        ("Revenue at Risk", 10, '"R$ "#,##0'),
        ("SLA Health Status", 11, "@"),
    ]
    for offset, (lbl, col_idx, fmt) in enumerate(lookup_fields):
        c_col = 3 + offset
        col_let = get_column_letter(col_idx)
        h_cell = ws.cell(row=4, column=c_col, value=lbl)
        h_cell.font = Font(name="Segoe UI", size=9, bold=True, color=WHITE)
        h_cell.fill = PatternFill("solid", fgColor=TEAL)
        h_cell.alignment = Alignment(horizontal="center", vertical="center")
        h_cell.border = THIN_BORDER

        v_cell = ws.cell(
            row=5,
            column=c_col,
            value=f'=IFERROR(INDEX(${col_let}${t_start+1}:${col_let}${t_end}, MATCH($B$5, $A${t_start+1}:$A${t_end}, 0)), "Not Found")',
        )
        v_cell.font = Font(name="Segoe UI", size=10, bold=True, color=SLATE_DARK)
        v_cell.fill = PatternFill("solid", fgColor=WHITE)
        v_cell.number_format = fmt
        v_cell.alignment = Alignment(horizontal="center", vertical="center")
        v_cell.border = THIN_BORDER

    # Conditional Formatting for SLA Health Status & Late Rate
    ws.conditional_formatting.add(
        f"K{t_start+1}:K{t_end}",
        CellIsRule(
            operator="equal",
            formula=['"Red - Action Required"'],
            fill=PatternFill("solid", fgColor=RED_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=RED_TXT),
        ),
    )
    ws.conditional_formatting.add(
        f"K{t_start+1}:K{t_end}",
        CellIsRule(
            operator="equal",
            formula=['"Amber - Watch"'],
            fill=PatternFill("solid", fgColor=AMBER_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=AMBER_TXT),
        ),
    )
    ws.conditional_formatting.add(
        f"K{t_start+1}:K{t_end}",
        CellIsRule(
            operator="equal",
            formula=['"Green - Healthy"'],
            fill=PatternFill("solid", fgColor=GREEN_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=GREEN_TXT),
        ),
    )

    ws.auto_filter.ref = f"A{t_start}:K{t_end}"
    ws.freeze_panes = f"A{t_start+1}"
    auto_fit_columns(ws)


def build_tab4_high_risk_actions(wb: openpyxl.Workbook, data: dict[str, pd.DataFrame]) -> None:
    ws = wb.create_sheet("High_Risk_Action_List")
    style_banner(
        ws,
        "Operations Action List — Top 150 High-Risk Sellers (AI #2 LightGBM)",
        "Prioritized by Total Revenue at SLA Risk | Ready for weekly operations & carrier review",
        9,
    )
    df = data["high_risk_sellers"].copy()
    end_row = write_styled_table(
        ws,
        df,
        start_row=4,
        headers=[
            "Seller ID",
            "State",
            "Total Orders",
            "High-Risk Orders",
            "Avg Predicted Late Prob",
            "Actual Late Rate",
            "Total GMV (R$)",
            "Revenue at SLA Risk (R$)",
            "Primary Risk Driver",
        ],
        num_formats={
            2: "#,##0",
            3: "#,##0",
            4: "0.0%",
            5: "0.0%",
            6: '"R$ "#,##0',
            7: '"R$ "#,##0',
        },
        header_color=NAVY,
    )
    ws.conditional_formatting.add(
        f"F5:F{end_row}",
        CellIsRule(
            operator="greaterThanOrEqual",
            formula=["0.15"],
            fill=PatternFill("solid", fgColor=RED_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=RED_TXT),
        ),
    )
    ws.auto_filter.ref = f"A4:I{end_row}"
    ws.freeze_panes = "A5"
    auto_fit_columns(ws)


def build_tab5_anomaly_report(wb: openpyxl.Workbook, data: dict[str, pd.DataFrame]) -> None:
    ws = wb.create_sheet("Anomaly_Exception_Report")
    style_banner(
        ws,
        "Zero-LLM Data Quality & KPI Anomaly Exception Queue (AI #3)",
        "Top 500 prioritized alerts (Rolling 30d Z-Score + Deterministic Rules + Isolation Forest)",
        10,
    )
    df = data["anomalies"].copy()
    df["qa_status"] = "Open"
    end_row = write_styled_table(
        ws,
        df,
        start_row=4,
        headers=[
            "Anomaly ID",
            "Scope",
            "Entity / Date ID",
            "Anomaly Date",
            "Metric / Rule",
            "Metric Value",
            "Severity",
            "Detection Method",
            "Reason",
            "QA Sign-Off Status",
        ],
        num_formats={5: "0.00"},
        header_color=TEAL,
    )
    ws.conditional_formatting.add(
        f"G5:G{end_row}",
        CellIsRule(
            operator="equal",
            formula=['"High"'],
            fill=PatternFill("solid", fgColor=RED_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=RED_TXT),
        ),
    )
    ws.conditional_formatting.add(
        f"G5:G{end_row}",
        CellIsRule(
            operator="equal",
            formula=['"Medium"'],
            fill=PatternFill("solid", fgColor=AMBER_BG),
            font=Font(name="Segoe UI", size=10, bold=True, color=AMBER_TXT),
        ),
    )
    ws.auto_filter.ref = f"A4:J{end_row}"
    ws.freeze_panes = "A5"
    auto_fit_columns(ws, max_width=52)


def main() -> None:
    EXCEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    print("Fetching live analytics data from PostgreSQL (olist_analytics)...")
    data = fetch_pg_data()

    wb = openpyxl.Workbook()
    build_tab1_executive_summary(wb, data)
    build_tab2_whatif_simulator(wb, data)
    build_tab3_seller_lookup(wb, data)
    build_tab4_high_risk_actions(wb, data)
    build_tab5_anomaly_report(wb, data)

    wb.save(EXCEL_OUT)
    print(f"Saved Excel workbook -> {EXCEL_OUT}")
    print(f"Sheets created: {wb.sheetnames}")


if __name__ == "__main__":
    main()
