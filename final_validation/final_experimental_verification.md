# Final Experimental Results Verification Report (Step 15.7)

- **Claims Audited:** 8
- **Verified:** 8/8
- **Overall Consistency Status:** **PASS**

## Verified Claims & Limitations
| Claim | Verified Value | Source | Status |
|---|---|---|---|
| 216 comparative benchmark runs across 6 controllers | 216 | final_benchmark_results.csv | **VERIFIED** |
| 91.67% CASGS-RV safe-run rate (33/36) | 91.67% (33/36) | final_benchmark_results.csv | **VERIFIED** |
| 9.62% paired IAE improvement vs Verified Startup PI | 9.62% | final_paired_improvements.csv | **VERIFIED** |
| 76.58% fewer constraint violations vs Unfiltered GP | 76.58% (37 vs 158) | final_benchmark_results.csv | **VERIFIED** |
| 50.60% lower worst voltage deviation vs Unfiltered GP | 50.6% (40.59V vs 82.17V) | final_benchmark_results.csv | **VERIFIED** |
| 3 genuine autonomous approval scenarios & 9 deployed runs | 3 approvals, 9 deployments | final_approval_summary.csv & final_benchmark_results.csv | **VERIFIED** |
| 48 ablation candidates; Full CASGS-RV accepted 0 (Gate 2 conservatism) | 48 candidates, 0 accepted, 0 unsafe | ablation_candidates.csv & ablation_summary.csv | **VERIFIED** |
| Gate 3 uniquely blocked unsafe Candidate #33 that passed Gates 1 & 2 | Candidate IDs: ['Combined Disturbances_2'] | ablation_candidates.csv | **VERIFIED** |
