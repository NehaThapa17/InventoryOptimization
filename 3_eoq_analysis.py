"""
=============================================================================
Module 3: Economic Order Quantity (EOQ) Analysis - BASELINE METHOD
=============================================================================
Computes unconstrained EOQ for each SKU independently.
Serves as baseline for comparison with constrained optimization.

Mathematical Model:
  EOQ_i = sqrt(2 * μ_i * O_i / (c_i * h_r))
  
  Where:
    μ_i = annual demand for SKU i
    O_i = ordering cost per order
    c_i = unit cost
    h_r = holding cost rate (%)

Date: April 15, 2026
Status: Phase 2 Implementation
=============================================================================
"""

import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')


class EOQAnalysis:
    """
    Computes Economic Order Quantity for each SKU independently.
    Ignores warehouse capacity and budget constraints (unconstrained solution).
    """
    
    def __init__(self, sku_parameters_path='sku_parameters_complete.csv',
                 constraints_path='global_constraints.csv'):
        """
        Initialize with complete parameter data.
        
        Args:
            sku_parameters_path: Path to preprocessed SKU parameters
            constraints_path: Path to global constraints
        """
        self.sku_data = pd.read_csv(sku_parameters_path)
        self.constraints = pd.read_csv(constraints_path, index_col=0, header=None)[1]
        self.eoq_results = None
        
    def compute_eoq(self, verbose=True):
        """
        Compute Economic Order Quantity per SKU.
        
        Formula: EOQ_i = sqrt(2 * μ_i * O_i / (c_i * h_r))
        
        Returns:
            self (for chaining)
        """
        # Ensure we have annual demand
        if 'annual_demand' not in self.sku_data.columns:
            self.sku_data['annual_demand'] = self.sku_data['mu'] * 52
        
        # Extract parameters
        mu_annual = self.sku_data['annual_demand'].values
        O = self.sku_data['ordering_cost'].values
        c = self.sku_data['unit_cost'].values
        h_r = self.sku_data['holding_cost_rate'].values
        
        # Compute EOQ = sqrt(2 * μ * O / (c * h_r))
        denominator = c * h_r
        denominator = np.where(denominator > 0, denominator, 1.0)  # Avoid division by zero
        
        eoq = np.sqrt((2 * mu_annual * O) / denominator)
        
        self.sku_data['EOQ'] = eoq
        
        if verbose:
            print(f"✓ EOQ computed for {len(self.sku_data)} SKUs:")
            print(f"  Range: {self.sku_data['EOQ'].min():.1f} to {self.sku_data['EOQ'].max():.1f} units")
            print(f"  Mean: {self.sku_data['EOQ'].mean():.1f} units")
            print(f"  Median: {self.sku_data['EOQ'].median():.1f} units")
        
        return self
    
    def compute_ordering_costs(self, verbose=True):
        """
        Compute annual ordering costs under EOQ policy.
        
        Formula: Ordering Cost = (μ_i / EOQ_i) * O_i
        
        Returns:
            self (for chaining)
        """
        mu_annual = self.sku_data['annual_demand'].values
        eoq = self.sku_data['EOQ'].values
        O = self.sku_data['ordering_cost'].values
        
        # Avoid division by zero
        eoq = np.where(eoq > 0, eoq, 1.0)
        
        ordering_cost_annual = (mu_annual / eoq) * O
        
        self.sku_data['ordering_cost_annual'] = ordering_cost_annual
        
        if verbose:
            total = ordering_cost_annual.sum()
            print(f"✓ Annual ordering costs:")
            print(f"  Total: {total:,.0f} AED")
            print(f"  Range: {ordering_cost_annual.min():.0f} - {ordering_cost_annual.max():.0f} AED/SKU")
            print(f"  Mean: {ordering_cost_annual.mean():.0f} AED/SKU")
        
        return self
    
    def compute_holding_costs(self, verbose=True):
        """
        Compute annual holding costs (cycle stock + safety stock).
        
        Formulas:
        - Cycle stock holding: (EOQ_i / 2) * c_i * h_r
        - Safety stock holding: S_i * c_i * h_r
        
        Where S_i is pre-computed safety stock from parameter estimation.
        
        Returns:
            self (for chaining)
        """
        eoq = self.sku_data['EOQ'].values
        c = self.sku_data['unit_cost'].values
        h_r = self.sku_data['holding_cost_rate'].values
        
        # Cycle stock holding
        cycle_holding = (eoq / 2) * c * h_r
        
        # Safety stock holding
        S = self.sku_data['safety_stock'].values
        safety_holding = S * c * h_r
        
        # Total holding
        total_holding = cycle_holding + safety_holding
        
        self.sku_data['cycle_holding_cost_annual'] = cycle_holding
        self.sku_data['safety_holding_cost_annual'] = safety_holding
        self.sku_data['holding_cost_annual'] = total_holding
        
        if verbose:
            print(f"✓ Annual holding costs:")
            print(f"  Cycle stock total: {cycle_holding.sum():,.0f} AED")
            print(f"  Safety stock total: {safety_holding.sum():,.0f} AED")
            print(f"  Combined total: {total_holding.sum():,.0f} AED")
            print(f"  Mean per SKU: {total_holding.mean():.0f} AED")
        
        return self
    
    def compute_total_costs(self, verbose=True):
        """
        Compute TOTAL ANNUAL COST under EOQ policy.
        
        Formula: TC_i = Ordering Cost + Cycle Holding + Safety Holding
        
        (Note: Does NOT include stockout penalties since 95% service level is met)
        
        Returns:
            self (for chaining)
        """
        total_cost = (
            self.sku_data['ordering_cost_annual'].values +
            self.sku_data['holding_cost_annual'].values
        )
        
        self.sku_data['total_annual_cost_eoq'] = total_cost
        
        if verbose:
            print(f"✓ Total annual inventory cost (EOQ policy):")
            print(f"  Total: {total_cost.sum():,.0f} AED")
            print(f"  Range: {total_cost.min():.0f} - {total_cost.max():.0f} AED/SKU")
            print(f"  Mean: {total_cost.mean():.0f} AED/SKU")
        
        return self
    
    def check_feasibility(self, verbose=True):
        """
        Check if unconstrained EOQ violates capacity or budget constraints.
        (Expected to violate - that's why we need constrained optimization)
        
        Returns:
            dict: Feasibility results
        """
        results = {}
        
        # Warehouse capacity check
        eoq_volume = self.sku_data['EOQ'].values * self.sku_data['volume_liters'].values
        total_volume_eoq = eoq_volume.sum()
        capacity_m3 = float(self.constraints['warehouse_capacity_m3'])
        capacity_violated = total_volume_eoq > capacity_m3 * 1000  # Convert to liters
        
        results['capacity_check'] = {
            'total_volume_needed': total_volume_eoq,
            'capacity_available': capacity_m3 * 1000,
            'utilization_pct': 100 * total_volume_eoq / (capacity_m3 * 1000),
            'violated': capacity_violated
        }
        
        # Budget check
        inventory_value_eoq = (self.sku_data['EOQ'].values * self.sku_data['unit_cost'].values).sum()
        budget = float(self.constraints['total_budget'])
        budget_violated = inventory_value_eoq > budget
        
        results['budget_check'] = {
            'total_investment_needed': inventory_value_eoq,
            'budget_available': budget,
            'utilization_pct': 100 * inventory_value_eoq / budget,
            'violated': budget_violated
        }
        
        if verbose:
            print(f"✓ Feasibility check (unconstrained EOQ):")
            print(f"\n  Warehouse Capacity:")
            cap_result = results['capacity_check']
            status = "❌ VIOLATED" if cap_result['violated'] else "✓ OK"
            print(f"    Status: {status}")
            print(f"    Volume needed: {cap_result['total_volume_needed']:,.0f} L")
            print(f"    Capacity: {cap_result['capacity_available']:,.0f} L")
            print(f"    Utilization: {cap_result['utilization_pct']:.1f}%")
            
            print(f"\n  Budget:")
            bud_result = results['budget_check']
            status = "❌ VIOLATED" if bud_result['violated'] else "✓ OK"
            print(f"    Status: {status}")
            print(f"    Investment needed: {bud_result['total_investment_needed']:,.0f} AED")
            print(f"    Budget: {bud_result['budget_available']:,.0f} AED")
            print(f"    Utilization: {bud_result['utilization_pct']:.1f}%")
            
            if cap_result['violated'] or bud_result['violated']:
                print(f"\n  ⚠️  Constraints violated! Constrained optimization required.")
        
        return results
    
    def get_eoq_summary(self):
        """Generate summary report of EOQ analysis."""
        summary = f"""
        EOQ ANALYSIS SUMMARY (UNCONSTRAINED)
        ====================================
        
        Total SKUs analyzed: {len(self.sku_data)}
        
        Order Quantities:
          Mean EOQ: {self.sku_data['EOQ'].mean():.1f} units
          Median: {self.sku_data['EOQ'].median():.1f} units
          Range: [{self.sku_data['EOQ'].min():.1f}, {self.sku_data['EOQ'].max():.1f}]
          Std Dev: {self.sku_data['EOQ'].std():.1f} units
        
        Annual Costs (Total):
          Ordering: {self.sku_data['ordering_cost_annual'].sum():,.0f} AED
          Cycle holding: {self.sku_data['cycle_holding_cost_annual'].sum():,.0f} AED
          Safety stock: {self.sku_data['safety_holding_cost_annual'].sum():,.0f} AED
          ________________
          TOTAL: {self.sku_data['total_annual_cost_eoq'].sum():,.0f} AED
        
        Inventory Levels:
          Total EOQ units: {self.sku_data['EOQ'].sum():,.0f}
          Total safety stock: {self.sku_data['safety_stock'].sum():,.0f}
          Average on-hand: {(self.sku_data['EOQ']/2 + self.sku_data['safety_stock']).sum():,.0f}
        
        Investment Value:
          Total inventory value: {(self.sku_data['EOQ']*self.sku_data['unit_cost']).sum():,.0f} AED
          Safety stock value: {(self.sku_data['safety_stock']*self.sku_data['unit_cost']).sum():,.0f} AED
        """
        return summary
    
    def get_results_dataframe(self):
        """Return EOQ results for export/comparison."""
        return self.sku_data[[
            'Product_ID', 'Product_Name', 'Category', 'Annual_Demand' if 'Annual_Demand' in self.sku_data.columns else 'annual_demand',
            'EOQ', 'safety_stock', 'ordering_cost_annual', 'holding_cost_annual',
            'total_annual_cost_eoq', 'unit_cost', 'service_level'
        ]].copy()


def main():
    """Example usage of EOQAnalysis."""
    
    print("="*70)
    print("METHOD 1: ECONOMIC ORDER QUANTITY (EOQ) - BASELINE")
    print("="*70)
    
    # Initialize
    print("\n0. Loading parameter data...")
    eoq = EOQAnalysis('sku_parameters_complete.csv', 'global_constraints.csv')
    
    # Compute EOQ
    print("\n1. Computing EOQ per SKU...")
    eoq.compute_eoq(verbose=True)
    
    # Compute costs
    print("\n2. Computing annual ordering costs...")
    eoq.compute_ordering_costs(verbose=True)
    
    print("\n3. Computing annual holding costs...")
    eoq.compute_holding_costs(verbose=True)
    
    print("\n4. Computing total annual costs...")
    eoq.compute_total_costs(verbose=True)
    
    # Check feasibility
    print("\n5. Checking feasibility of unconstrained EOQ...")
    feasibility = eoq.check_feasibility(verbose=True)
    
    # Summary
    print(eoq.get_eoq_summary())
    
    # Save results
    print("\n6. Saving EOQ analysis results...")
    eoq_results = eoq.get_results_dataframe()
    eoq_results.to_csv('eoq_baseline_results.csv', index=False)
    print("   ✓ Saved to: eoq_baseline_results.csv")
    
    # Save feasibility check
    pd.DataFrame({
        'Check': ['Capacity', 'Budget'],
        'Violated': [feasibility['capacity_check']['violated'], feasibility['budget_check']['violated']],
        'Utilization_%': [feasibility['capacity_check']['utilization_pct'], feasibility['budget_check']['utilization_pct']]
    }).to_csv('eoq_feasibility_check.csv', index=False)
    print("   ✓ Saved to: eoq_feasibility_check.csv")
    
    return eoq, eoq_results, feasibility


if __name__ == '__main__':
    eoq, results, feasibility = main()
    print("\n✓ EOQ baseline analysis complete. Ready for constrained optimization.")
