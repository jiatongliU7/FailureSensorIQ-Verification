# Fixed 80-relation strong scaling

Offline measurements; scripted I/O is synthetic waiting, not real model inference.

| Workload | Workers | Median s | Cases/s | Speedup | Efficiency | p95 completion ms |
|---|---:|---:|---:|---:|---:|---:|
| local_dry_run | 1 | 0.1130 | 708.08 | 1.00× | 100.0% | 106.29 |
| local_dry_run | 2 | 0.1113 | 719.00 | 1.02× | 50.8% | 104.89 |
| local_dry_run | 4 | 0.1206 | 663.23 | 0.94× | 23.4% | 110.15 |
| local_dry_run | 8 | 0.1674 | 477.89 | 0.67× | 8.4% | 109.11 |
| scripted_io | 1 | 5.8307 | 13.72 | 1.00× | 100.0% | 5539.40 |
| scripted_io | 2 | 2.9875 | 26.78 | 1.95× | 97.6% | 2848.77 |
| scripted_io | 4 | 1.5003 | 53.32 | 3.89× | 97.2% | 1431.95 |
| scripted_io | 8 | 0.8149 | 98.18 | 7.16× | 89.4% | 770.75 |

All per-case semantic signatures match across workers and trials. Setup excluded above; see runs.json.
