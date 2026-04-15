"""
=============================================================================
Module 1: Data Preprocessing for Inventory Optimization
=============================================================================
Loads, cleans, and aggregates demand data from sales_transactions and
weekly_features to compute demand statistics (μ, σ) per SKU.

Date: April 15, 2026
Status: Phase 2 Implementation
=============================================================================
"""

import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')


class DataPreprocessor:
    """
    Loads and preprocesses raw data for inventory optimization.
    
    Attributes:
        data_dir: Path to CSV files
        sales_transactions: Raw order-level data
        product_catalogue: SKU metadata
        weekly_features: Temporal features (seasonality, promotions)
        demand_by_sku: Aggregated weekly demand per SKU
    """
    
    def __init__(self, data_dir='./'):
        """Initialize and load all data files."""
        self.data_dir = Path(data_dir)
        self.sales_transactions = None
        self.product_catalogue = None
        self.weekly_features = None
        self.demand_by_sku = None
        self.demand_stats = None
        
    def load_data(self, verbose=True):
        """
        Load all required CSV files.
        
        Returns:
            dict: Status of each file loaded
        """
        files = {
            'product_catalogue': 'product_catalogue.csv',
            'sales_transactions': 'sales_transactions.csv',
            'weekly_features': 'weekly_features.csv'
        }
        
        status = {}
        for key, filename in files.items():
            filepath = self.data_dir / filename
            if filepath.exists():
                df = pd.read_csv(filepath)
                setattr(self, key, df)
                status[key] = f"✓ Loaded {len(df):,} rows"
                if verbose:
                    print(f"  [{key}] {len(df):,} rows × {len(df.columns)} cols")
            else:
                status[key] = f"❌ Not found: {filepath}"
                if verbose:
                    print(f"  [{key}] ❌ File not found")
        
        return status
    
    def parse_dates(self):
        """Convert date columns to datetime format."""
        if self.sales_transactions is not None:
            self.sales_transactions['Date'] = pd.to_datetime(self.sales_transactions['Date'])
        
        if self.weekly_features is not None:
            self.weekly_features['Week_Start_Date'] = pd.to_datetime(
                self.weekly_features['Week_Start_Date']
            )
        
        return self
    
    def aggregate_to_weekly(self, aggregation_column='Quantity', verbose=True):
        """
        Aggregate sales_transactions to weekly level per SKU.
        
        Args:
            aggregation_column: Which column to sum (default: 'Quantity')
            verbose: Print progress
            
        Returns:
            pd.DataFrame: Weekly demand by SKU
        """
        if self.sales_transactions is None:
            raise ValueError("sales_transactions not loaded. Call load_data() first.")
        
        # Extract week start date (Monday of each week)
        df = self.sales_transactions.copy()
        df['Week'] = df['Date'].dt.to_period('W').dt.start_time
        
        # Aggregate by Product_ID and Week
        weekly_agg = df.groupby(['Product_ID', 'Week']).agg({
            aggregation_column: 'sum',
            'Unit_Price': 'mean',
            'Revenue': 'sum'
        }).reset_index()
        
        self.demand_by_sku = weekly_agg
        
        if verbose:
            n_products = weekly_agg['Product_ID'].nunique()
            n_weeks = weekly_agg['Week'].nunique()
            print(f"✓ Aggregated to weekly: {n_products} SKUs × {n_weeks} weeks")
        
        return self.demand_by_sku
    
    def detect_and_flag_outliers(self, sigma_threshold=3.0, verbose=True):
        """
        Detect demand outliers using z-score method.
        Assumes outliers are due to promotions (which should be flagged separately).
        
        Args:
            sigma_threshold: Flag if demand > μ + sigma_threshold*σ
            verbose: Print results
            
        Returns:
            dict: Outlier statistics
        """
        if self.demand_by_sku is None:
            raise ValueError("Demand must be aggregated first. Call aggregate_to_weekly().")
        
        df = self.demand_by_sku.copy()
        
        # Compute statistics per SKU
        outlier_info = {}
        outlier_rows = []
        
        for product_id in df['Product_ID'].unique():
            product_data = df[df['Product_ID'] == product_id]['Quantity']
            mean = product_data.mean()
            std = product_data.std()
            
            if std > 0:
                threshold = mean + sigma_threshold * std
                is_outlier = product_data > threshold
                n_outliers = is_outlier.sum()
                
                if n_outliers > 0:
                    outlier_info[product_id] = {
                        'mean': mean,
                        'std': std,
                        'threshold': threshold,
                        'n_outliers': n_outliers,
                        'pct_outliers': 100 * n_outliers / len(product_data)
                    }
                    
                    outlier_rows.extend(
                        df[(df['Product_ID'] == product_id) & is_outlier].index.tolist()
                    )
        
        # Mark outliers in dataframe
        self.demand_by_sku['is_outlier'] = False
        self.demand_by_sku.loc[outlier_rows, 'is_outlier'] = True
        
        if verbose:
            n_total_weeks = len(self.demand_by_sku)
            n_outlier_weeks = len(outlier_rows)
            print(f"✓ Outlier detection: {n_outlier_weeks}/{n_total_weeks} weeks flagged "
                  f"({100*n_outlier_weeks/n_total_weeks:.1f}%)")
            if outlier_info:
                print(f"  Products with outliers: {len(outlier_info)}")
        
        return outlier_info
    
    def flag_promotional_periods(self, verbose=True):
        """
        Flag demand during promotional periods using weekly_features.
        Weeks with promotions often have inflated demand.
        
        Args:
            verbose: Print results
            
        Returns:
            pd.DataFrame: Updated demand_by_sku with promotion flags
        """
        if self.weekly_features is None or self.demand_by_sku is None:
            raise ValueError("Both weekly_features and demand_by_sku required.")
        
        # Identify promotion columns
        promotion_cols = [col for col in self.weekly_features.columns 
                         if col.startswith('Is_')]
        
        # Merge weekly features
        df = self.demand_by_sku.copy()
        features = self.weekly_features[['Week_Start_Date'] + promotion_cols].copy()
        features['Week'] = features['Week_Start_Date']
        
        df = df.merge(features[['Week'] + promotion_cols], on='Week', how='left')
        
        # Flag if any promotion active
        df['is_promotional'] = df[promotion_cols].any(axis=1)
        
        self.demand_by_sku = df
        
        if verbose:
            n_promo_weeks = df['is_promotional'].sum()
            print(f"✓ Promotional periods: {n_promo_weeks} weeks flagged")
            print(f"  Promotion types: {', '.join(promotion_cols)}")
        
        return self.demand_by_sku
    
    def compute_demand_statistics(self, exclude_outliers=True, exclude_promotions=False, verbose=True):
        """
        Compute demand statistics (μ, σ) per SKU.
        Optionally excludes outliers and/or promotional periods.
        
        Args:
            exclude_outliers: Remove outlier weeks (default: True)
            exclude_promotions: Remove promotional weeks (default: False)
            verbose: Print results
            
        Returns:
            pd.DataFrame: Demand statistics with columns [Product_ID, mu, sigma, n_weeks]
        """
        if self.demand_by_sku is None:
            raise ValueError("Demand must be aggregated first.")
        
        df = self.demand_by_sku.copy()
        
        # Apply filters
        if exclude_outliers and 'is_outlier' in df.columns:
            df = df[~df['is_outlier']]
        
        if exclude_promotions and 'is_promotional' in df.columns:
            df = df[~df['is_promotional']]
        
        # Compute statistics per SKU
        stats = df.groupby('Product_ID').agg({
            'Quantity': ['mean', 'std', 'count']
        }).reset_index()
        
        stats.columns = ['Product_ID', 'mu', 'sigma', 'n_weeks']
        
        # Handle zero std (constant demand)
        stats['sigma'] = stats['sigma'].fillna(0.01)  # Avoid division by zero
        
        # Filter by minimum history
        MIN_WEEKS = 8
        stats_filtered = stats[stats['n_weeks'] >= MIN_WEEKS].copy()
        
        self.demand_stats = stats_filtered
        
        if verbose:
            total_products = stats.shape[0]
            used_products = stats_filtered.shape[0]
            removed = total_products - used_products
            print(f"✓ Demand statistics computed:")
            print(f"  Products with ≥{MIN_WEEKS} weeks history: {used_products}/{total_products}")
            if removed > 0:
                print(f"  Products excluded (insufficient history): {removed}")
            print(f"  Mean demand range: {stats_filtered['mu'].min():.1f} to {stats_filtered['mu'].max():.1f} units/week")
            print(f"  Std dev range: {stats_filtered['sigma'].min():.2f} to {stats_filtered['sigma'].max():.2f}")
        
        return self.demand_stats
    
    def merge_with_catalogue(self, verbose=True):
        """
        Merge demand statistics with product metadata.
        
        Returns:
            pd.DataFrame: Merged data with [Product_ID, Category, Price, mu, sigma, ...]
        """
        if self.demand_stats is None or self.product_catalogue is None:
            raise ValueError("Both demand_stats and product_catalogue required.")
        
        merged = self.demand_stats.merge(
            self.product_catalogue[['Product_ID', 'Product_Name', 'Category', 'Sub_Category', 
                                   'Price', 'Price_Tier', 'Supplier']],
            on='Product_ID',
            how='left'
        )
        
        if verbose:
            print(f"✓ Merged with catalogue: {len(merged)} SKUs with full metadata")
        
        return merged
    
    def get_summary_report(self):
        """Generate summary statistics of preprocessed data."""
        if self.demand_stats is None:
            return "No demand statistics computed yet."
        
        report = f"""
        DATA PREPROCESSING SUMMARY
        ==========================
        Total SKUs with ≥8 weeks history: {len(self.demand_stats)}
        Demand (units/week):
          Mean: {self.demand_stats['mu'].mean():.1f}
          Std:  {self.demand_stats['mu'].std():.1f}
          Min:  {self.demand_stats['mu'].min():.1f}
          Max:  {self.demand_stats['mu'].max():.1f}
        
        Variability (σ):
          Mean: {self.demand_stats['sigma'].mean():.2f}
          Range: [{self.demand_stats['sigma'].min():.2f}, {self.demand_stats['sigma'].max():.2f}]
        
        History depth:
          Min weeks: {self.demand_stats['n_weeks'].min():.0f}
          Max weeks: {self.demand_stats['n_weeks'].max():.0f}
        """
        return report


def main():
    """Example usage of DataPreprocessor."""
    
    print("="*70)
    print("PHASE 2: DATA PREPROCESSING")
    print("="*70)
    
    # Initialize
    preproc = DataPreprocessor('./')
    
    # Load data
    print("\n1. Loading data...")
    preproc.load_data(verbose=True)
    
    # Parse dates
    print("\n2. Parsing dates...")
    preproc.parse_dates()
    
    # Aggregate to weekly
    print("\n3. Aggregating to weekly...")
    preproc.aggregate_to_weekly(verbose=True)
    
    # Detect outliers
    print("\n4. Detecting outliers...")
    preproc.detect_and_flag_outliers(sigma_threshold=3.0, verbose=True)
    
    # Flag promotions
    print("\n5. Flagging promotional periods...")
    preproc.flag_promotional_periods(verbose=True)
    
    # Compute statistics (exclude outliers, include promotions for now)
    print("\n6. Computing demand statistics...")
    stats = preproc.compute_demand_statistics(
        exclude_outliers=True,
        exclude_promotions=False,
        verbose=True
    )
    
    # Merge with catalogue
    print("\n7. Merging with product metadata...")
    merged_data = preproc.merge_with_catalogue(verbose=True)
    
    # Summary report
    print(preproc.get_summary_report())
    
    # Save results
    print("\n8. Saving preprocessed data...")
    merged_data.to_csv('preprocessed_demand_data.csv', index=False)
    print("   ✓ Saved to: preprocessed_demand_data.csv")
    
    return preproc, merged_data


if __name__ == '__main__':
    preproc, merged_data = main()
    print("\n✓ Data preprocessing complete. Ready for parameter estimation.")
