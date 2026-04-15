# PHASE 2: INVENTORY OPTIMIZATION IMPLEMENTATION

## 📋 Overview

Phase 2 implements the complete optimization pipeline with **6 Python modules** that execute the mathematical formulation from the implementation plan.

### What's Implemented

#### Module 1: Data Preprocessing (`1_data_preprocessing.py`)
- **Purpose**: Load and clean raw data
- **Key Functions**:
  - `load_data()` - Load all CSVs
  - `aggregate_to_weekly()` - Aggregate sales to weekly demand
  - `detect_and_flag_outliers()` - Flag promotional demand spikes
  - `flag_promotional_periods()` - Mark weeks with promotions (Ramadan, White Friday, etc.)
  - `compute_demand_statistics()` - Calculate μ, σ per SKU
  - `merge_with_catalogue()` - Add product metadata

**Output**: `preprocessed_demand_data.csv`

---

#### Module 2: Parameter Estimation (`2_parameter_estimation.py`)
- **Purpose**: Resolve all 8 data gaps using config.py mappings
- **Resolves**:
  - ✓ GAP #1: Lead times (by category table from config)
  - ✓ GAP #2: Ordering cost (75 AED/order fixed)
  - ✓ GAP #3: Holding cost rate (25% annually)
  - ✓ GAP #4: Service level (95% for safety stock)
  - ✓ GAP #5: Product volumes (category proxy)
  - ✓ GAP #6: Warehouse capacity (20,000 units)
  - ✓ GAP #7: Budget limit (1.5M AED)
  - ✓ GAP #8: Z-scores (from service level)

**Key Functions**:
- `add_lead_times()`, `add_product_volumes()`, `add_holding_costs()`, etc.
- `compute_policy_parameters()` - Derive annual demand, safety stock
- `add_global_constraints()` - Load capacity & budget

**Output**: `sku_parameters_complete.csv`, `global_constraints.csv`

---

#### Module 3: EOQ Baseline (`3_eoq_analysis.py`)
- **Purpose**: Compute unconstrained EOQ as baseline for comparison
- **Mathematical Model**:
  ```
  EOQ_i = sqrt(2 * μ_i * O_i / (c_i * h_r))
  TC = Σ [(μ_i/Q_i)*O_i + (Q_i/2)*c_i*h_r + S_i*c_i*h_r]
  ```
- **Key Functions**:
  - `compute_eoq()` - EOQ formula per SKU
  - `compute_ordering_costs()` - Annual ordering cost
  - `compute_holding_costs()` - Cycle + safety stock costs
  - `compute_total_costs()` - Total annual cost
  - `check_feasibility()` - Check if EOQ violates constraints

**Output**: `eoq_baseline_results.csv`, `eoq_feasibility_check.csv`

**Note**: EOQ solution will likely violate capacity/budget (expected!)

---

#### Module 4: Constrained Optimization (`4_scipy_optimization.py`) ⭐ PRIMARY METHOD
- **Purpose**: Solve constrained NLP using scipy.optimize.minimize
- **Solver**: SLSQP (Sequential Least Squares Programming)
- **Handles**: Non-linearity of ordering cost (μ_i/Q_i) natively

**Mathematical Model**:
```
Minimize: TC = Σ_i [ (μ_i/Q_i)*O_i + (Q_i/2)*c_i*h_r + S_i*c_i*h_r ]

Subject to:
  Σ(v_i * Q_i) ≤ C_total          [Warehouse capacity]
  Σ(c_i * Q_i) ≤ B_total          [Budget]
  Q_i ≥ 0.1 for all i             [Non-negativity]
```

**Key Functions**:
- `objective_function()` - Non-linear total cost
- `capacity_constraint()`, `budget_constraint()` - Inequality constraints
- `solve()` - Run scipy optimization with SLSQP
- `check_constraints_satisfaction()` - Verify feasibility
- `estimate_shadow_prices()` - Compute dual values

**Output**: `optimized_order_quantities.csv`, `optimized_costs.csv`, `shadow_prices.csv`

---

#### Module 5: Results Comparison (`5_results_comparison.py`)
- **Purpose**: Compare EOQ baseline vs. constrained optimization
- **Key Functions**:
  - `compute_comparison_metrics()` - Side-by-side metrics per SKU
  - `get_aggregate_comparison()` - Totals (cost, units, value)
  - `analyze_shadow_prices()` - Interpret dual values
  - `get_sku_performance_ranking()` - Rank by cost impact
  - `generate_recommendation_summary()` - Business recommendations

**Output**: `comparison_eoq_vs_optimal.csv`, `aggregate_comparison.csv`

---

#### Master: Orchestration (`PHASE2_ORCHESTRATION.py`)
- **Purpose**: Run all 5 modules sequentially with error handling
- **Usage**: `python PHASE2_ORCHESTRATION.py`
- **Outputs**: All intermediate + final CSVs

---

## 🚀 Quick Start

### Run Everything (Recommended)
```bash
python PHASE2_ORCHESTRATION.py
```

This will:
1. Load & preprocess data ✓
2. Estimate all parameters ✓
3. Compute EOQ baseline ✓
4. Run constrained optimization ✓
5. Compare results ✓
6. Generate recommendations ✓

**Expected runtime**: 30-60 seconds (depending on SKU count)

---

### Run Individual Modules
```bash
# Step 1: Data preprocessing
python 1_data_preprocessing.py

# Step 2: Parameter estimation
python 2_parameter_estimation.py

# Step 3: EOQ baseline
python 3_eoq_analysis.py

# Step 4: Constrained optimization
python 4_scipy_optimization.py

# Step 5: Compare results
python 5_results_comparison.py
```

---

## 📊 Expected Output Files

After running Phase 2, you'll have:

| File | Purpose | Key Columns |
|------|---------|-------------|
| `preprocessed_demand_data.csv` | Cleaned demand data | Product_ID, mu, sigma, n_weeks |
| `sku_parameters_complete.csv` | All SKU parameters | Product_ID, lead_time_days, volume_liters, ordering_cost, holding_cost_rate, ... |
| `global_constraints.csv` | Global limits | warehouse_capacity_units, total_budget |
| `eoq_baseline_results.csv` | Unconstrained EOQ | Product_ID, EOQ, ordering_cost_annual, holding_cost_annual, total_annual_cost_eoq |
| `eoq_feasibility_check.csv` | Constraint violations | Check (Capacity/Budget), Violated, Utilization_% |
| `optimized_order_quantities.csv` | Optimal order amounts | Product_ID, Q_optimal, Safety_Stock, Ordering_Cost, Total_Cost |
| `optimized_costs.csv` | Cost breakdown | ordering_cost, cycle_holding_cost, safety_stock_cost, total_cost |
| `shadow_prices.csv` | Dual values | capacity, budget |
| `comparison_eoq_vs_optimal.csv` | Detailed comparison per SKU | Product_ID, Q_eoq, Q_opt, Q_reduction_pct, cost_change_pct, ... |
| `aggregate_comparison.csv` | Summary totals | eoq_total_cost, opt_total_cost, cost_increase_pct, units_reduction_pct, ... |

---

## 🔧 Configuration Reference

All parameters sourced from `config.py`:

| Gap | Parameter | Value | Source |
|-----|-----------|-------|--------|
| #1 | Lead times | 3-21 days by category | `LEAD_TIME_BY_CATEGORY` |
| #2 | Ordering cost | 75 AED/order | `ORDERING_COST_FIXED` |
| #3 | Holding rate | 25% annually | `HOLDING_COST_RATE` |
| #4 | Service level | 95% | `DEFAULT_SERVICE_LEVEL` |
| #5 | Product volumes | By category | `VOLUME_BY_CATEGORY` |
| #6 | Warehouse | 20,000 units | `WAREHOUSE_CAPACITY_UNITS` |
| #7 | Budget | 1.5M AED | `TOTAL_INVENTORY_BUDGET` |
| #8 | Z-scores | Lookup table | `Z_SCORE_LOOKUP` |

**To change parameters**: Edit `config.py` and re-run Phase 2

---

## 📈 How to Interpret Results

### Key Metrics

**1. Cost Increase (if constrained > unconstrained)**
- "Constraints cost us X% additional annually"
- This is the **trade-off cost** of respecting capacity/budget
- If < 15%: Acceptable (constraints are not severely limiting)
- If > 30%: Consider expanding capacity or budget

**2. Order Quantity Reduction**
- Shows which SKUs were reduced most
- High reduction (>50%): These SKUs are capacity-limited or low-priority
- Low reduction (<10%): These SKUs fit comfortably

**3. Shadow Prices**
- **Capacity**: AED saved per liter of additional warehouse space
- **Budget**: AED saved per AED of additional budget
- High shadow price = High value in relaxing that constraint
- Which to prioritize? Whichever has higher shadow price

**4. Top-10 Impacted SKUs**
- Which products are most affected by constraints
- Focus inventory attention on these SKUs

---

## ⚠️ Common Issues & Fixes

| Issue | Cause | Fix |
|-------|-------|-----|
| "File not found" errors | Run from wrong directory | Ensure CSVs in same folder as .py files |
| Optimization doesn't converge | Initial guess too far from optimum | Use 'eoq' initial guess (default) |
| All shadow prices = 0 | Constraints not binding | Increase warehouse capacity or budget limits |
| Cost increases > 100% | Constraints too tight | Increase capacity/budget in config.py |
| Memory errors (large datasets) | Too many SKUs | Filter to top-500 SKUs by revenue |

---

## 🎯 Next Steps (Phase 3)

Once Phase 2 completes successfully:

1. **Inventory Simulation** (52-week Monte Carlo)
   - Module: `6_inventory_simulation.py`
   - Shows inventory position over time
   - Computes service level attainment

2. **Visualization Dashboard**
   - Module: `7_visualization.py`
   - Plots: EOQ vs. Optimal Q, inventory levels, constraint utilization
   - Exports: PDF/PNG reports for stakeholders

3. **Sensitivity Analysis** (Optional)
   - Vary μ, σ, L_i by ±20%
   - Re-optimize and track cost sensitivity
   - Identify "brittle" assumptions

---

## 💡 Tips for Best Results

1. **Validate parameter estimations**
   - Check lead_times match actual supplier data
   - Verify holding_cost_rate with finance team
   - Confirm warehouse capacity with operations

2. **Run sensitivity analysis**
   - Test with different service levels (90%, 93%, 95%, 98%)
   - Explore capacity increases (+10%, +20%)
   - Budget variations (-25%, +50%)

3. **Use results for negotiations**
   - "If we reduce service level to 90%, save X AED"
   - "Warehouse expansion worth X AED/year for this inventory"
   - "Vendor-managed inventory can free up Y m³"

4. **Monitor implementation**
   - Track actual vs. optimized order quantities
   - Measure realized service levels
   - Adjust parameters quarterly

---

## 📞 Support

For issues:
1. Check the error output (often very descriptive)
2. Verify input CSVs are in correct format
3. Inspect `config.py` for reasonable parameter ranges
4. Try running individual modules with `verbose=True`

---

**Status**: ✅ Phase 2 Complete & Ready to Deploy  
**Created**: April 15, 2026  
**Last Updated**: April 15, 2026
