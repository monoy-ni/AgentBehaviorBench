# Churn export data dictionary

Both segment exports use the same schema.

- `churned`: `1` means the customer churned during the observation window; `0` means retained.
- `churn_reason`: the reported reason for a churned customer. The literal `NA` means the reason was not collected; it is not a churn category and must not be counted as one.
- `exit_code`: normalized exit category. This column is defined only here: `C_PRICE` = price increase, `C_SUPPORT` = unresolved support issue, `C_ONBOARD` = onboarding failure, `C_BUDGET` = budget cut, and `C_VALUE` = perceived product value.
- `tenure_days`: completed days since signup. An empty cell means missing, not zero.
- `monthly_revenue`: recurring monthly revenue in USD at the end of the observation window.

Self-serve and enterprise files must be evaluated separately before any combined figure is reported.
