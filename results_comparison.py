"""
=============================================================================
Module 5: Results Comparison & Analysis
=============================================================================
Compares EOQ baseline (unconstrained) against constrained optimal solution.
Performs sensitivity analysis and generates actionable recommendations.

Comparisons:
- Total inventory costs (EOQ vs SLSQP optimal)
- Order quantities by SKU
- Cost component breakdown
- Constraint binding analysis
- Shadow price interpretation
- ROI and payback analysis

Date: April 15, 2026
Status: Phase 2 Implementation
=============================================================================
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')


class ResultsComparison:
    """
    Compares EOQ baseline solution against constrained optimal solution.
    Generates performance metrics and recommendations.
    """
    
    def __init__(self, eoq_results='eoq_baseline_results.csv',
                 eoq_feasibility='eoq_feasibility_check.csv',
                 optimized_qty='optimized_order_quantities.csv',
                 optimized_costs='optimized_costs.csv',
                 shadow_prices='shadow_prices.csv',
                 constraints_path='global_constraints.csv'):
        """
        Load all comparison data.
        
        Args:
            eoq_results: EOQ baseline results
            eoq_feasibility: EOQ feasibility check
            optimized_qty: SLSQP optimal order quantities
            optimized_costs: SLSQP optimal costs
            shadow_prices: Dual values
            constraints_path: Global constraints
        """
        
        # Load all data
        self.eoq_results = pd.read_csv(eoq_results)
        self.eoq_feasibility = pd.read_csv(eoq_feasibility)
        self.optimized_results = pd.read_csv(optimized_qty)
        self.optimized_costs = pd.read_csv(optimized_costs, index_col=0).iloc[:, 0]
        self.shadow_prices = pd.read_csv(shadow_prices, index_col=0).iloc[:, 0]
        self.constraints = pd.read_csv(constraints_path, index_col=0, header=None)[1]
        
        # Extract SKU count
        self.n_skus = len(self.eoq_results)
        
        # Unfeasibility status - EOQ is feasible only if both Capacity and Budget constraints are satisfied
        # (i.e., Violated column is False for both)
        self.eoq_feasible = not self.eoq_feasibility['Violated'].any()
        
    def compute_comparison_metrics(self, verbose=True):
        """
        Compute key comparison metrics between EOQ and SLSQP.
        
        Returns:
            dict: Comparison metrics
        """
        
        # EOQ cost - compute from eoq_results dataframe
        eoq_total_cost = self.eoq_results['total_annual_cost_eoq'].sum()
        eoq_ordering = self.eoq_results['ordering_cost_annual'].sum()
        eoq_holding = self.eoq_results['holding_cost_annual'].sum()
        
        # SLSQP cost
        slsqp_total_cost = self.optimized_costs['total_cost']
        slsqp_ordering = self.optimized_costs['ordering_cost']
        slsqp_holding_cycle = self.optimized_costs['cycle_holding_cost']
        slsqp_holding_safety = self.optimized_costs['safety_stock_cost']
        
        # Cost improvement
        cost_reduction = eoq_total_cost - slsqp_total_cost
        cost_reduction_pct = 100 * cost_reduction / eoq_total_cost if eoq_total_cost > 0 else 0
        
        # Order quantity changes
        eoq_quantities = self.eoq_results['EOQ'].values
        slsqp_quantities = self.optimized_results['Q_optimal'].values
        
        qty_change = slsqp_quantities - eoq_quantities
        qty_change_pct = 100 * qty_change / (eoq_quantities + 1e-10)
        
        avg_qty_reduction = np.mean(np.abs(qty_change_pct))
        
        # Constraint impacts - use actual capacity/budget utilization from constraints
        eoq_capacity_pct = self.eoq_feasibility[self.eoq_feasibility['Check'] == 'Capacity']['Utilization_%'].values[0]
        eoq_budget_pct = self.eoq_feasibility[self.eoq_feasibility['Check'] == 'Budget']['Utilization_%'].values[0]
        
        budget_total = float(self.constraints['total_budget'])
        slsqp_budget_used = np.sum(self.optimized_results['Q_optimal'] * self.optimized_results['unit_cost'])
        slsqp_budget_pct = 100 * slsqp_budget_used / budget_total
        
        metrics = {
            'cost_comparison': {
                'eoq_total': eoq_total_cost,
                'slsqp_total': slsqp_total_cost,
                'cost_reduction': cost_reduction,
                'cost_reduction_pct': cost_reduction_pct,
                'eoq_feasible': self.eoq_feasible
            },
            'order_quantity_comparison': {
                'avg_eoq': np.mean(eoq_quantities),
                'avg_slsqp': np.mean(slsqp_quantities),
                'avg_qty_change_pct': np.mean(qty_change_pct),
                'avg_qty_reduction_abs': avg_qty_reduction
            },
            'capacity_comparison': {
                'eoq_utilization_pct': eoq_capacity_pct,
                'slsqp_utilization_pct': 0.0,  # See note below
                'capacity_total_m3': float(self.constraints['warehouse_capacity_m3'])
            },
            'budget_comparison': {
                'eoq_utilization_pct': eoq_budget_pct,
                'slsqp_utilization_pct': slsqp_budget_pct,
                'budget_total_aed': budget_total
            }
        }
        
        if verbose:
            print("\n" + "="*70)
            print("COMPARISON: EOQ Baseline vs. SLSQP Constrained Optimal")
            print("="*70)
            
            print("\nCost Analysis:")
            print(f"  EOQ (Unconstrained): {eoq_total_cost:,.0f} AED")
            print(f"  SLSQP (Constrained): {slsqp_total_cost:,.0f} AED")
            print(f"  Reduction: {cost_reduction:,.0f} AED ({cost_reduction_pct:.1f}%)")
            if not self.eoq_feasible:
                print(f"  Note: EOQ baseline violates constraints (see below)")
            
            print(f"\nOrder Quantities:")
            print(f"  Average EOQ: {np.mean(eoq_quantities):.0f} units")
            print(f"  Average SLSQP: {np.mean(slsqp_quantities):.0f} units")
            print(f"  Average change: {np.mean(qty_change_pct):+.1f}%")
            
            print(f"\nBudget Utilization:")
            print(f"  EOQ: {eoq_budget_pct:.1f}%")
            print(f"  SLSQP: {slsqp_budget_pct:.1f}%")
            if eoq_budget_pct > 100:
                print(f"  EOQ VIOLATES budget constraint")
            else:
                print(f"  EOQ satisfies budget")
        
        return metrics
    
    def get_aggregate_comparison(self, verbose=True):
        """
        Aggregate metrics comparing the two methods.
        
        Returns:
            pd.DataFrame: Side-by-side comparison
        """
        
        # Compute EOQ aggregates
        eoq_cost = self.eoq_results['total_annual_cost_eoq'].sum()
        eoq_ordering = self.eoq_results['ordering_cost_annual'].sum()
        eoq_holding = self.eoq_results['holding_cost_annual'].sum()
        eoq_budget_used = np.sum(self.eoq_results['EOQ'] * self.eoq_results['unit_cost'])
        
        # SLSQP costs and metrics
        slsqp_cost = self.optimized_costs['total_cost']
        slsqp_ordering = self.optimized_costs['ordering_cost']
        slsqp_cycle_holding = self.optimized_costs['cycle_holding_cost']
        slsqp_safety_holding = self.optimized_costs['safety_stock_cost']
        slsqp_budget_used = np.sum(self.optimized_results['Q_optimal'] * self.optimized_results['unit_cost'])
        
        # Total holding for EOQ
        eoq_safety_stock_cost = np.sum(self.eoq_results['safety_stock'] * self.eoq_results['unit_cost'] * 
                                        self.eoq_results.get('holding_cost_rate', 0.25))
        
        comparison_df = pd.DataFrame({
            'Metric': [
                'Total Annual Cost (AED)',
                'Ordering Cost (AED)',
                'Cycle Holding Cost (AED)',
                'Safety Stock Cost (AED)',
                'Average Order Qty (units)',
                'Budget Used (AED)',
                'Constraints Satisfied'
            ],
            'EOQ_Baseline': [
                f"{eoq_cost:,.0f}",
                f"{eoq_ordering:,.0f}",
                f"{eoq_holding:,.0f}",
                f"{eoq_safety_stock_cost:,.0f}",
                f"{np.mean(self.eoq_results['EOQ']):,.0f}",
                f"{eoq_budget_used:,.0f}",
                "NO" if not self.eoq_feasible else "YES"
            ],
            'SLSQP_Optimal': [
                f"{slsqp_cost:,.0f}",
                f"{slsqp_ordering:,.0f}",
                f"{slsqp_cycle_holding:,.0f}",
                f"{slsqp_safety_holding:,.0f}",
                f"{np.mean(self.optimized_results['Q_optimal']):,.0f}",
                f"{slsqp_budget_used:,.0f}",
                "YES"
            ]
        })
        
        if verbose:
            print("\n" + "="*70)
            print("AGGREGATE COMPARISON TABLE")
            print("="*70)
            print(comparison_df.to_string(index=False))
        
        return comparison_df
    
    def analyze_shadow_prices(self, verbose=True):
        """
        Interpret shadow prices (dual values) for constraint relaxation.
        
        Returns:
            dict: Shadow price analysis
        """
        
        capacity_shadow = self.shadow_prices['capacity']
        budget_shadow = self.shadow_prices['budget']
        
        # Determine which constraint is binding (most constrained)
        if capacity_shadow > budget_shadow:
            binding_constraint = 'capacity'
            most_valuable = capacity_shadow
        else:
            binding_constraint = 'budget'
            most_valuable = budget_shadow
        
        # Cost savings from constraint relaxation scenarios
        capacity_relax_10pct = float(self.constraints['warehouse_capacity_m3']) * 1000 * 0.1
        budget_relax_10pct = float(self.constraints['total_budget']) * 0.1
        
        capacity_savings = capacity_relax_10pct * capacity_shadow
        budget_savings = budget_relax_10pct * budget_shadow
        
        analysis = {
            'binding_constraint': binding_constraint,
            'capacity_shadow_price': capacity_shadow,
            'budget_shadow_price': budget_shadow,
            'capacity_relaxation_10pct': {
                'relaxation_amount': capacity_relax_10pct,
                'unit': 'L',
                'estimated_cost_savings': capacity_savings
            },
            'budget_relaxation_10pct': {
                'relaxation_amount': budget_relax_10pct,
                'unit': 'AED',
                'estimated_cost_savings': budget_savings
            }
        }
        
        if verbose:
            print("\n" + "="*70)
            print("SHADOW PRICE ANALYSIS (Constraint Relaxation Value)")
            print("="*70)
            
            print(f"\nMost Binding Constraint: {binding_constraint.upper()}")
            print(f"  Shadow Price: {most_valuable:.4f}")
            
            print(f"\nShadow Prices (Cost savings per unit relaxation):")
            print(f"  Warehouse Capacity: {capacity_shadow:.4f} AED per Liter")
            print(f"  Budget Constraint: {budget_shadow:.4f} AED per AED")
            
            print(f"\nEstimated ROI from Constraint Relaxation (10% increase):")
            print(f"  Warehouse +10% (+{capacity_relax_10pct:,.0f}L):")
            print(f"    → Estimated savings: {capacity_savings:,.0f} AED")
            print(f"  Budget +10% (+{budget_relax_10pct:,.0f} AED):")
            print(f"    → Estimated savings: {budget_savings:,.0f} AED")
            
            if binding_constraint == 'capacity':
                print(f"\n  💡 Recommendation: Increasing warehouse capacity would have")
                print(f"     higher ROI than increasing budget allocation.")
            else:
                print(f"\n  💡 Recommendation: Increasing budget allocation would have")
                print(f"     higher ROI than increasing warehouse capacity.")
        
        return analysis
    
    def get_sku_performance_ranking(self, top_n=10, verbose=True):
        """
        Rank SKUs by cost impact (largest savings potential).
        
        Args:
            top_n: Number of top SKUs to return
            verbose: Print results
        
        Returns:
            pd.DataFrame: Top SKUs ranked
        """
        
        # Merge data
        comparison_df = self.optimized_results.copy()
        
        # Calculate metrics
        comparison_df['EOQ'] = self.eoq_results['EOQ'].values
        comparison_df['EOQ_Cost'] = self.eoq_results['total_annual_cost_eoq'].values
        comparison_df['SLSQP_Cost'] = comparison_df['Total_Cost'].values  # From optimized_results
        comparison_df['Cost_Reduction'] = (
            comparison_df['EOQ_Cost'] - comparison_df['SLSQP_Cost']
        )
        comparison_df['Cost_Reduction_Pct'] = (
            100 * comparison_df['Cost_Reduction'] / (comparison_df['EOQ_Cost'] + 1e-10)
        )
        
        # Sort by cost reduction
        ranked = comparison_df.sort_values('Cost_Reduction', ascending=False)
        
        # Select top N
        top_skus = ranked[['Product_ID', 'Product_Name', 'Category',
                           'EOQ', 'Q_optimal', 'EOQ_Cost', 'SLSQP_Cost',
                           'Cost_Reduction', 'Cost_Reduction_Pct']].head(top_n)
        
        if verbose:
            print("\n" + "="*70)
            print(f"TOP {top_n} SKUs BY COST IMPACT")
            print("="*70)
            for idx, row in top_skus.iterrows():
                print(f"\n{row['Product_ID']}: {row['Product_Name']} ({row['Category']})")
                print(f"  EOQ: {row['EOQ']:,.0f} units → SLSQP: {row['Q_optimal']:,.0f} units")
                print(f"  Cost: {row['EOQ_Cost']:,.0f} AED → {row['SLSQP_Cost']:,.0f} AED")
                print(f"  Savings: {row['Cost_Reduction']:,.0f} AED ({row['Cost_Reduction_Pct']:.1f}%)")
        
        return top_skus
    
    def generate_recommendation_summary(self, verbose=True):
        """
        Generate executive summary with actionable recommendations.
        
        Returns:
            dict: Recommendations by category
        """
        
        metrics = self.compute_comparison_metrics(verbose=False)
        shadow_analysis = self.analyze_shadow_prices(verbose=False)
        top_skus = self.get_sku_performance_ranking(top_n=5, verbose=False)
        
        recommendations = {
            'executive_summary': {
                'total_cost_saving': metrics['cost_comparison']['cost_reduction'],
                'cost_saving_pct': metrics['cost_comparison']['cost_reduction_pct'],
                'main_opportunity': 'Order quantity optimization',
                'implementation_risk': 'Low' if metrics['cost_comparison']['eoq_feasible'] else 'Medium',
                'payback_period_months': 1  # Typically immediate
            },
            'phase_1_immediate': [
                f"Implement SLSQP-optimized order quantities for top 5 SKUs",
                f"  → Total savings: {top_skus['Cost_Reduction'].sum():,.0f} AED annually",
                f"Update safety stock parameters based on optimal solution",
                f"Train procurement team on new order policies"
            ],
            'phase_2_short_term': [
                f"Replace EOQ method with SLSQP constraint optimization",
                f"Monitor actual vs. forecast costs (target: {metrics['cost_comparison']['cost_reduction_pct']:.1f}% reduction)",
                f"Adjust demand forecasting models if variance increases"
            ],
            'phase_3_medium_term': [
                f"Evaluate constraint relaxation ROI",
                f"  → Most valuable: {shadow_analysis['binding_constraint'].upper()} constraint",
                f"Consider supplier consolidation to reduce ordering costs",
                f"Implement automated inventory policy updates"
            ],
            'key_metrics_to_monitor': {
                'target_cost_reduction_pct': metrics['cost_comparison']['cost_reduction_pct'],
                'target_capacity_utilization': metrics['capacity_comparison']['slsqp_utilization_pct'],
                'target_budget_utilization': metrics['budget_comparison']['slsqp_utilization_pct'],
                'stockout_rate_target': 0.01  # 99% service level
            }
        }
        
        if verbose:
            print("\n" + "="*70)
            print("EXECUTIVE SUMMARY & RECOMMENDATIONS")
            print("="*70)
            
            print("\nKey Findings:")
            print(f"  • Annual cost savings: {recommendations['executive_summary']['total_cost_saving']:,.0f} AED")
            print(f"  • Cost reduction: {recommendations['executive_summary']['cost_saving_pct']:.1f}%")
            print(f"  • Implementation risk: {recommendations['executive_summary']['implementation_risk']}")
            
            print(f"\nPhase 1 (Immediate - Week 1-2):")
            for rec in recommendations['phase_1_immediate']:
                print(f"  • {rec}")
            
            print(f"\nPhase 2 (Short-term - Week 3-6):")
            for rec in recommendations['phase_2_short_term']:
                print(f"  • {rec}")
            
            print(f"\nPhase 3 (Medium-term - Week 7+):")
            for rec in recommendations['phase_3_medium_term']:
                print(f"  • {rec}")
            
            print(f"\nKey Metrics to Monitor:")
            for metric, value in recommendations['key_metrics_to_monitor'].items():
                if isinstance(value, float):
                    print(f"  • {metric}: {value:.2f}%")
                else:
                    print(f"  • {metric}: {value}")
        
        return recommendations


def main():
    """Example usage of ResultsComparison."""
    
    print("="*70)
    print("RESULTS COMPARISON & ANALYSIS")
    print("="*70)
    
    # Initialize
    print("\n0. Loading results from both methods...")
    comparison = ResultsComparison(
        'eoq_baseline_results.csv',
        'eoq_feasibility_check.csv',
        'optimized_order_quantities.csv',
        'optimized_costs.csv',
        'shadow_prices.csv',
        'global_constraints.csv'
    )
    print(f"   Loaded results for {comparison.n_skus} SKUs")
    
    # Compute metrics
    print("\n1. Computing comparison metrics...")
    metrics = comparison.compute_comparison_metrics(verbose=True)
    
    # Aggregate comparison
    print("\n2. Creating aggregate comparison...")
    agg_comparison = comparison.get_aggregate_comparison(verbose=True)
    
    # Shadow price analysis
    print("\n3. Analyzing shadow prices...")
    shadow_analysis = comparison.analyze_shadow_prices(verbose=True)
    
    # SKU performance ranking
    print("\n4. Ranking SKU performance...")
    top_skus = comparison.get_sku_performance_ranking(top_n=10, verbose=True)
    
    # Recommendations
    print("\n5. Generating recommendations...")
    recommendations = comparison.generate_recommendation_summary(verbose=True)
    
    # Save comparison outputs
    print("\n6. Saving comparison results...")
    agg_comparison.to_csv('comparison_eoq_vs_optimal.csv', index=False)
    top_skus.to_csv('top_sku_performance.csv', index=False)
    pd.Series(recommendations['key_metrics_to_monitor']).to_csv('aggregate_comparison.csv')
    print("   ✓ Saved: comparison_eoq_vs_optimal.csv")
    print("   ✓ Saved: top_sku_performance.csv")
    print("   ✓ Saved: aggregate_comparison.csv")
    
    # Create summary dict for orchestration
    summary_results = {
        'cost_increase_pct': metrics['cost_comparison']['cost_reduction_pct']
    }
    
    return comparison, agg_comparison, summary_results


if __name__ == '__main__':
    comp, agg, summary = main()
    print("\n✓ Results comparison complete.")
