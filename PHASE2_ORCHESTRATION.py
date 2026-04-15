"""
=============================================================================
PHASE 2 ORCHESTRATION: Run All Modules in Sequence
=============================================================================
Master script that executes the complete Phase 2 inventory optimization pipeline.

Pipeline:
1. Data Preprocessing (1_data_preprocessing.py)
2. Parameter Estimation (2_parameter_estimation.py)
3. EOQ Baseline Analysis (3_eoq_analysis.py)
4. Constrained Optimization (4_scipy_optimization.py)
5. Results Comparison (5_results_comparison.py)

Expected output files:
  - preprocessed_demand_data.csv
  - sku_parameters_complete.csv
  - global_constraints.csv
  - eoq_baseline_results.csv
  - eoq_feasibility_check.csv
  - optimized_order_quantities.csv
  - optimized_costs.csv
  - shadow_prices.csv
  - comparison_eoq_vs_optimal.csv
  - aggregate_comparison.csv

Date: April 15, 2026
=============================================================================
"""

import sys
import traceback
from pathlib import Path
import time


def run_phase2_pipeline(verbose=True):
    """
    Execute complete Phase 2 pipeline.
    
    Returns:
        dict: Status of each step
    """
    
    status = {
        'success': False,
        'steps': {},
        'errors': [],
        'total_time': 0
    }
    
    start_time = time.time()
    
    try:
        # ===== STEP 1: DATA PREPROCESSING =====
        print("\n" + "="*70)
        print("PHASE 2 - STEP 1: DATA PREPROCESSING")
        print("="*70)
        
        step1_start = time.time()
        try:
            from data_preprocessing import main as preproc_main
            preproc, merged_data = preproc_main()
            status['steps']['data_preprocessing'] = {
                'status': 'success',
                'time': time.time() - step1_start,
                'n_skus': len(merged_data)
            }
            print("✓ Step 1 complete")
        except Exception as e:
            status['steps']['data_preprocessing'] = {'status': 'failed', 'error': str(e)}
            status['errors'].append(f"Data Preprocessing: {str(e)}")
            print(f"❌ Step 1 failed: {str(e)}")
            traceback.print_exc()
            return status
        
        # ===== STEP 2: PARAMETER ESTIMATION =====
        print("\n" + "="*70)
        print("PHASE 2 - STEP 2: PARAMETER ESTIMATION")
        print("="*70)
        
        step2_start = time.time()
        try:
            from parameter_estimation import main as param_main
            mapper, sku_data, constraints = param_main()
            status['steps']['parameter_estimation'] = {
                'status': 'success',
                'time': time.time() - step2_start,
                'n_skus': len(sku_data)
            }
            print("✓ Step 2 complete")
        except Exception as e:
            status['steps']['parameter_estimation'] = {'status': 'failed', 'error': str(e)}
            status['errors'].append(f"Parameter Estimation: {str(e)}")
            print(f"❌ Step 2 failed: {str(e)}")
            traceback.print_exc()
            return status
        
        # ===== STEP 3: EOQ BASELINE =====
        print("\n" + "="*70)
        print("PHASE 2 - STEP 3: EOQ BASELINE ANALYSIS")
        print("="*70)
        
        step3_start = time.time()
        try:
            from eoq_analysis import main as eoq_main
            eoq, eoq_results, eoq_feas = eoq_main()
            status['steps']['eoq_analysis'] = {
                'status': 'success',
                'time': time.time() - step3_start,
                'total_cost': eoq_results['total_annual_cost_eoq'].sum()
            }
            print("✓ Step 3 complete")
        except Exception as e:
            status['steps']['eoq_analysis'] = {'status': 'failed', 'error': str(e)}
            status['errors'].append(f"EOQ Analysis: {str(e)}")
            print(f"❌ Step 3 failed: {str(e)}")
            traceback.print_exc()
            return status
        
        # ===== STEP 4: CONSTRAINED OPTIMIZATION =====
        print("\n" + "="*70)
        print("PHASE 2 - STEP 4: CONSTRAINED SCIPY OPTIMIZATION")
        print("="*70)
        
        step4_start = time.time()
        try:
            from scipy_optimization import main as opt_main
            opt, opt_results, opt_costs, shadow_prices = opt_main()
            status['steps']['constrained_optimization'] = {
                'status': 'success',
                'time': time.time() - step4_start,
                'total_cost': opt_costs['total_cost']
            }
            print("✓ Step 4 complete")
        except Exception as e:
            status['steps']['constrained_optimization'] = {'status': 'failed', 'error': str(e)}
            status['errors'].append(f"Constrained Optimization: {str(e)}")
            print(f"❌ Step 4 failed: {str(e)}")
            traceback.print_exc()
            return status
        
        # ===== STEP 5: RESULTS COMPARISON =====
        print("\n" + "="*70)
        print("PHASE 2 - STEP 5: RESULTS COMPARISON & ANALYSIS")
        print("="*70)
        
        step5_start = time.time()
        try:
            from results_comparison import main as comp_main
            comp, comparison, agg_results = comp_main()
            status['steps']['results_comparison'] = {
                'status': 'success',
                'time': time.time() - step5_start,
                'cost_increase_pct': agg_results['cost_increase_pct']
            }
            print("✓ Step 5 complete")
        except Exception as e:
            status['steps']['results_comparison'] = {'status': 'failed', 'error': str(e)}
            status['errors'].append(f"Results Comparison: {str(e)}")
            print(f"❌ Step 5 failed: {str(e)}")
            traceback.print_exc()
            return status
        
        # All steps successful
        status['success'] = True
        status['total_time'] = time.time() - start_time
        
    except Exception as e:
        status['errors'].append(f"Pipeline Error: {str(e)}")
        traceback.print_exc()
    
    return status


def print_final_summary(status):
    """Print final summary of Phase 2 execution."""
    
    print("\n" + "="*70)
    print("PHASE 2 PIPELINE - FINAL SUMMARY")
    print("="*70)
    
    if status['success']:
        print("\n✓ PHASE 2 COMPLETED SUCCESSFULLY")
        print(f"\nExecution Time: {status['total_time']:.1f} seconds")
        
        print("\nStep-by-Step Results:")
        for step_name, step_result in status['steps'].items():
            if step_result['status'] == 'success':
                print(f"  ✓ {step_name}: {step_result['time']:.1f}s")
        
        print("\nOutput Files Generated:")
        output_files = [
            'preprocessed_demand_data.csv',
            'sku_parameters_complete.csv',
            'global_constraints.csv',
            'eoq_baseline_results.csv',
            'eoq_feasibility_check.csv',
            'optimized_order_quantities.csv',
            'optimized_costs.csv',
            'shadow_prices.csv',
            'comparison_eoq_vs_optimal.csv',
            'aggregate_comparison.csv'
        ]
        for f in output_files:
            fpath = Path(f)
            if fpath.exists():
                size_kb = fpath.stat().st_size / 1024
                print(f"  ✓ {f} ({size_kb:.1f} KB)")
            else:
                print(f"  ⚠ {f} (not found)")
        
        print("\n" + "="*70)
        print("READY FOR PHASE 3: Inventory Simulation & Visualization")
        print("="*70)
        
    else:
        print("\n❌ PHASE 2 FAILED")
        print(f"\nErrors encountered:")
        for error in status['errors']:
            print(f"  - {error}")
    
    return status['success']


def main():
    """Main entry point."""
    
    print("\n" + "="*70)
    print("PHASE 2: INVENTORY OPTIMIZATION PIPELINE")
    print("Date: April 15, 2026")
    print("="*70)
    print("\nThis pipeline executes all 5 Phase 2 modules:")
    print("  1. Data Preprocessing")
    print("  2. Parameter Estimation")
    print("  3. EOQ Baseline Analysis")
    print("  4. Constrained Optimization (scipy)")
    print("  5. Results Comparison & Analysis")
    
    # Run pipeline
    status = run_phase2_pipeline(verbose=True)
    
    # Print summary
    success = print_final_summary(status)
    
    return success


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
