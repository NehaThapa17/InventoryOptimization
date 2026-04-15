"""
=============================================================================
Module 2: Parameter Estimation & Configuration Mapping
=============================================================================
Adds missing parameters (lead times, volumes, costs, etc.) to preprocessed
demand data using category-based mappings from config.py.

Date: April 15, 2026
Status: Phase 2 Implementation
=============================================================================
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Import configuration
import config


class ParameterMapper:
    """
    Maps category-based parameters from config.py to individual SKUs.
    Fills all 8 data gaps with defaults and validated estimates.
    """
    
    def __init__(self, demand_data_path='preprocessed_demand_data.csv'):
        """
        Initialize with preprocessed demand data.
        
        Args:
            demand_data_path: Path to CSV from data_preprocessing module
        """
        self.sku_data = pd.read_csv(demand_data_path)
        self.parameter_log = []
        
    def add_lead_times(self, verbose=True):
        """
        GAP #1: Add lead times by category.
        
        Strategy:
        1. Try exact category-subcategory lookup
        2. Fall back to category
        3. Use DEFAULT_LEAD_TIME
        
        Returns:
            self (for chaining)
        """
        def get_lead_time(row):
            # Try specific subcategory
            category = row['Category']
            subcategory = row['Sub_Category']
            
            if category in config.LEAD_TIME_BY_CATEGORY:
                cat_dict = config.LEAD_TIME_BY_CATEGORY[category]
                if subcategory in cat_dict:
                    return cat_dict[subcategory]
            
            # Fall back to category average
            if category in config.LEAD_TIME_BY_CATEGORY:
                cat_dict = config.LEAD_TIME_BY_CATEGORY[category]
                return np.mean(list(cat_dict.values()))
            
            # Use default
            return config.DEFAULT_LEAD_TIME
        
        self.sku_data['lead_time_days'] = self.sku_data.apply(get_lead_time, axis=1)
        
        if verbose:
            print(f"✓ Lead times added:")
            print(f"  Range: {self.sku_data['lead_time_days'].min():.0f} to "
                  f"{self.sku_data['lead_time_days'].max():.0f} days")
            print(f"  Mean: {self.sku_data['lead_time_days'].mean():.1f} days")
        
        return self
    
    def add_product_volumes(self, verbose=True):
        """
        GAP #5: Add product volumes by category.
        
        Strategy:
        1. Try subcategory lookup in category volume tables
        2. Use category-level volume estimate
        3. Fallback formula: v ≈ 0.003 × unit_price
        
        Returns:
            self (for chaining)
        """
        def get_volume(row):
            category = row['Category']
            subcategory = row['Sub_Category']
            price = row['unit_cost']  # Changed from 'Price' to 'unit_cost' (renamed in add_unit_costs)
            
            # Try specific subcategory
            if category in config.VOLUME_BY_CATEGORY:
                cat_dict = config.VOLUME_BY_CATEGORY[category]
                if isinstance(cat_dict, dict):
                    if subcategory in cat_dict:
                        return cat_dict[subcategory]
                    # Use category average if dict
                    return np.mean(list(cat_dict.values()))
                else:
                    # Scalar value for whole category
                    return cat_dict
            
            # Fallback formula: volume ≈ 0.003 × price
            return max(0.01, config.DEFAULT_VOLUME_PER_PRICE * price)
        
        self.sku_data['volume_liters'] = self.sku_data.apply(get_volume, axis=1)
        
        if verbose:
            print(f"✓ Product volumes added:")
            print(f"  Range: {self.sku_data['volume_liters'].min():.3f} to "
                  f"{self.sku_data['volume_liters'].max():.3f} liters")
            print(f"  Mean: {self.sku_data['volume_liters'].mean():.3f} liters")
        
        return self
    
    def add_holding_costs(self, verbose=True):
        """
        GAP #3: Add holding cost rates by category.
        
        Uses HOLDING_COST_BY_CATEGORY or DEFAULT (25%).
        
        Returns:
            self (for chaining)
        """
        def get_holding_rate(row):
            category = row['Category']
            
            if category in config.HOLDING_COST_BY_CATEGORY:
                return config.HOLDING_COST_BY_CATEGORY[category]
            
            return config.HOLDING_COST_RATE
        
        self.sku_data['holding_cost_rate'] = self.sku_data.apply(get_holding_rate, axis=1)
        
        if verbose:
            print(f"✓ Holding cost rates added (% of unit cost annually):")
            print(f"  Range: {100*self.sku_data['holding_cost_rate'].min():.1f}% to "
                  f"{100*self.sku_data['holding_cost_rate'].max():.1f}%")
            print(f"  Mean: {100*self.sku_data['holding_cost_rate'].mean():.1f}%")
        
        return self
    
    def add_ordering_costs(self, method='fixed', verbose=True):
        """
        GAP #2: Add ordering cost per order.
        
        Args:
            method: 'fixed' (uniform 75 AED) or 'by_supplier' (varies by supplier)
            
        Returns:
            self (for chaining)
        """
        if method == 'fixed':
            self.sku_data['ordering_cost'] = config.ORDERING_COST_FIXED
        elif method == 'by_supplier':
            def get_ordering_cost(row):
                supplier = row['Supplier']
                # Try to categorize supplier
                if 'Standard' in supplier or 'MegaSource' in supplier or 'Wholesale' in supplier:
                    return config.ORDERING_COST_BY_SUPPLIER['Standard']
                elif 'Atlas' in supplier or 'Premium' in supplier:
                    return config.ORDERING_COST_BY_SUPPLIER['Premium']
                else:
                    return config.ORDERING_COST_BY_SUPPLIER['Standard']
            
            self.sku_data['ordering_cost'] = self.sku_data.apply(get_ordering_cost, axis=1)
        
        if verbose:
            print(f"✓ Ordering costs added (AED per order):")
            print(f"  Method: {method}")
            print(f"  Range: {self.sku_data['ordering_cost'].min():.0f} to "
                  f"{self.sku_data['ordering_cost'].max():.0f} AED")
        
        return self
    
    def add_service_levels(self, method='default', verbose=True):
        """
        GAP #8: Add service level targets per SKU.
        
        Args:
            method: 'default' (uniform 95%) or 'by_price_tier'
            
        Returns:
            self (for chaining)
        """
        if method == 'default':
            self.sku_data['service_level'] = config.DEFAULT_SERVICE_LEVEL
        elif method == 'by_price_tier':
            def get_service_level(row):
                tier = row['Price_Tier']
                if tier in config.SERVICE_LEVEL_BY_PRICE_TIER:
                    return config.SERVICE_LEVEL_BY_PRICE_TIER[tier]
                return config.DEFAULT_SERVICE_LEVEL
            
            self.sku_data['service_level'] = self.sku_data.apply(get_service_level, axis=1)
        
        if verbose:
            print(f"✓ Service levels added:")
            print(f"  Method: {method}")
            print(f"  Range: {100*self.sku_data['service_level'].min():.1f}% to "
                  f"{100*self.sku_data['service_level'].max():.1f}%")
        
        return self
    
    def add_z_scores(self, verbose=True):
        """
        GAP #4 & #8: Add z-scores for safety stock calculation.
        
        Maps service level α to z-score from normal distribution.
        
        Returns:
            self (for chaining)
        """
        def get_z_score(service_level):
            # Round to nearest lookup value
            rounded_alpha = round(service_level, 2)
            if rounded_alpha in config.Z_SCORE_LOOKUP:
                return config.Z_SCORE_LOOKUP[rounded_alpha]
            # Linear interpolation
            alphas = sorted(config.Z_SCORE_LOOKUP.keys())
            for i, alpha in enumerate(alphas[:-1]):
                if alpha <= service_level < alphas[i+1]:
                    z1 = config.Z_SCORE_LOOKUP[alpha]
                    z2 = config.Z_SCORE_LOOKUP[alphas[i+1]]
                    # Linear interpolation
                    w = (service_level - alpha) / (alphas[i+1] - alpha)
                    return z1 + w * (z2 - z1)
            return config.Z_SCORE_LOOKUP[alphas[-1]]
        
        self.sku_data['z_score'] = self.sku_data['service_level'].apply(get_z_score)
        
        if verbose:
            print(f"✓ Z-scores added (for safety stock calculation):")
            print(f"  Range: {self.sku_data['z_score'].min():.3f} to "
                  f"{self.sku_data['z_score'].max():.3f}")
        
        return self
    
    def add_unit_costs(self, verbose=True):
        """
        Add unit costs from product_catalogue.
        (Already in data, but explicitly confirm for clarity)
        
        Returns:
            self (for chaining)
        """
        if 'Price' not in self.sku_data.columns:
            raise ValueError("Unit cost (Price) not in data")
        
        self.sku_data.rename(columns={'Price': 'unit_cost'}, inplace=True)
        
        if verbose:
            print(f"✓ Unit costs confirmed:")
            print(f"  Range: {self.sku_data['unit_cost'].min():.2f} to "
                  f"{self.sku_data['unit_cost'].max():.2f} AED")
        
        return self
    
    def compute_policy_parameters(self, verbose=True):
        """
        Compute derived parameters for inventory policy.
        
        Returns:
            self (for chaining)
        """
        # Annual demand (scale from weekly to annual)
        self.sku_data['annual_demand'] = self.sku_data['mu'] * 52
        
        # Reorder point (for periodic review, based on lead time demand + safety stock)
        self.sku_data['safety_stock'] = (
            self.sku_data['z_score'] * 
            self.sku_data['sigma'] * 
            np.sqrt(self.sku_data['lead_time_days'] / 365)
        )
        
        # Annual holding cost per unit
        self.sku_data['holding_cost_per_unit_per_year'] = (
            self.sku_data['unit_cost'] * 
            self.sku_data['holding_cost_rate']
        )
        
        if verbose:
            print(f"✓ Policy parameters computed:")
            print(f"  Annual demand: mean {self.sku_data['annual_demand'].mean():.0f} units")
            print(f"  Safety stock: mean {self.sku_data['safety_stock'].mean():.1f} units")
            print(f"  Holding cost/unit/year: mean {self.sku_data['holding_cost_per_unit_per_year'].mean():.2f} AED")
        
        return self
    
    def add_global_constraints(self, verbose=True):
        """
        Add global optimization constraints.
        
        GAP #6 & #7:
        - Warehouse capacity
        - Budget limit
        
        Returns:
            dict: Constraint values
        """
        constraints = {
            'warehouse_capacity_units': config.WAREHOUSE_CAPACITY_UNITS,
            'warehouse_capacity_m3': config.WAREHOUSE_CAPACITY_M3,
            'total_budget': config.TOTAL_INVENTORY_BUDGET,
            'optimization_method': config.SCIPY_METHOD
        }
        
        if verbose:
            print(f"✓ Global constraints defined:")
            print(f"  Warehouse capacity: {constraints['warehouse_capacity_units']:,} units "
                  f"({constraints['warehouse_capacity_m3']:,} m³)")
            print(f"  Total budget: {constraints['total_budget']:,} AED")
            print(f"  Optimization solver: {constraints['optimization_method']}")
        
        return constraints
    
    def get_complete_sku_data(self):
        """Return fully prepared SKU data for optimization."""
        return self.sku_data.copy()
    
    def get_summary(self):
        """Generate summary of all parameters added."""
        summary = f"""
        PARAMETER ESTIMATION SUMMARY
        ============================
        Total SKUs ready for optimization: {len(self.sku_data)}
        
        All 8 Data Gaps Resolved:
        ✓ GAP #1: Lead times            → {self.sku_data['lead_time_days'].mean():.1f} days (avg)
        ✓ GAP #2: Ordering costs        → {config.ORDERING_COST_FIXED:.0f} AED/order
        ✓ GAP #3: Holding costs         → {100*self.sku_data['holding_cost_rate'].mean():.1f}% annually
        ✓ GAP #4: Stockout penalty      → Implicit in service level
        ✓ GAP #5: Product volumes       → {self.sku_data['volume_liters'].mean():.3f} L (avg)
        ✓ GAP #6: Warehouse capacity    → {config.WAREHOUSE_CAPACITY_UNITS:,} units
        ✓ GAP #7: Budget limit          → {config.TOTAL_INVENTORY_BUDGET:,} AED
        ✓ GAP #8: Service levels        → {100*self.sku_data['service_level'].mean():.1f}% (avg)
        
        Key Statistics:
        - Annual demand per SKU: {self.sku_data['annual_demand'].mean():.0f} ± {self.sku_data['annual_demand'].std():.0f}
        - Safety stock per SKU: {self.sku_data['safety_stock'].mean():.1f} ± {self.sku_data['safety_stock'].std():.1f} units
        - Unit costs: {self.sku_data['unit_cost'].min():.0f} - {self.sku_data['unit_cost'].max():.0f} AED
        """
        return summary


def main():
    """Example usage of ParameterMapper."""
    
    print("="*70)
    print("PARAMETER ESTIMATION & CONFIGURATION MAPPING")
    print("="*70)
    
    # Validate configuration
    print("\n0. Validating configuration...")
    config.validate_config()
    
    # Initialize mapper
    print("\n1. Loading preprocessed demand data...")
    mapper = ParameterMapper('preprocessed_demand_data.csv')
    
    # Add all parameters (ALL 8 GAPS)
    print("\n2. Adding parameters...")
    
    mapper.add_unit_costs(verbose=True)
    mapper.add_lead_times(verbose=True)
    mapper.add_product_volumes(verbose=True)
    mapper.add_holding_costs(verbose=True)
    mapper.add_ordering_costs(method='fixed', verbose=True)
    mapper.add_service_levels(method='default', verbose=True)
    mapper.add_z_scores(verbose=True)
    
    # Compute derived parameters
    print("\n3. Computing derived parameters...")
    mapper.compute_policy_parameters(verbose=True)
    
    # Get constraints
    print("\n4. Adding global constraints...")
    constraints = mapper.add_global_constraints(verbose=True)
    
    # Get complete data
    sku_data = mapper.get_complete_sku_data()
    
    # Summary
    print(mapper.get_summary())
    
    # Save
    print("\n5. Saving complete parameter set...")
    sku_data.to_csv('sku_parameters_complete.csv', index=False)
    pd.Series(constraints).to_csv('global_constraints.csv')
    print("   ✓ Saved to: sku_parameters_complete.csv")
    print("   ✓ Saved to: global_constraints.csv")
    
    return mapper, sku_data, constraints


if __name__ == '__main__':
    mapper, sku_data, constraints = main()
    print("\n✓ Parameter estimation complete. Ready for EOQ analysis.")
