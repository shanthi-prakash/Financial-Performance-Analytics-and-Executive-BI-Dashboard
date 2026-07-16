# Data Quality Report

Rows reviewed: 128,218
Rejected rows: 22

| Check | Issues | Severity | Detail |
|---|---:|---|---|
| duplicate_transaction_id | 24 | high | Duplicate primary keys are removed except the first occurrence. |
| missing_values | 5 | medium | Missing unit prices are imputed from product medians. |
| invalid_region_reference | 5 | high | Invalid region references are rejected. |
| negative_net_revenue | 5 | high | Negative actual revenue is rejected. |
| gross_revenue_equation | 0 | medium | Gross revenue should equal units times price within tolerance. |
| high_revenue_outliers | 129 | low | High outliers are retained for executive review. |