# Project-Scoped Rules for Teleco Prefactura Conciliation Engine

## Core Principle: No Forced Mathematical Matching

- **Strict Business Rule Execution**: The calculation engine must strictly apply standard domain business rules (prorate calculations, start date unbilled days, end date inactive days, contractual tariff adjustments).
- **No Artificial Heuristics or Forced Adjustments**: Never modify, convert, or mutate classified records (such as converting cancelations into partial activations or altering days) solely to force a mathematical match (`PASS`) between `Delta Motor` and `Delta Real Prefactura`.
- **Inconsistencies Flagged as FAIL**: If a discrepancy exists between `Delta Motor` and `Delta Real Prefactura` under strict rule execution, the engine must report `FAIL`. This indicates a legitimate billing inconsistency or overcharge by the telecom provider that requires manual inspection by human analysts.

## Dual Movement & History Consistency Rules

- **Independent Dual Movements**: If a service experiences both an Activation and a Cancellation within the same month (e.g. starting after day 1 and canceling before day 29, or having separate detail rows for reactivation and cancellation), the engine must register and calculate BOTH movements independently in the audit analysis.
- **Annual Tariff Adjustment Lookup**: For any comparison crossing annual contract periods (`month_current.month == 1`), the calculation engine must dynamically fetch the configured `AnnualTariffConfig` adjustment rate (e.g. 5.1%) and apply it to the base December 55% contraprestacion total.
- **Last Day of Month Activations**: In standard commercial 30-day month accounting, activations occurring on the final day of a calendar month (e.g. February 28th in non-leap years, February 29th in leap years, or day 30 in 30-day months) have 0 active billing days in that month (`dias = 0`, `$0.00`), as billing begins on day 1 of the following month.

## Rule Engine & System Governance Policies

- **Extensible Rule Engine Architecture**: All commercial business rules (Commercial Days, IPC Adjustment, Provider Exceptions, Proration Rules) must be implemented as decoupled, independent Rule classes managed by a central `RuleEngine`. Ad-hoc `if/else` rule branching dispersed throughout code is strictly prohibited. Each rule must define a unique ID, single responsibility, `priority` integer, `rule_version` string, `applies(context)` scope predicate, and independent `evaluate(context)` logic.
- **Deterministic Rule Priority**: Every rule must declare an explicit `priority` integer. The `RuleEngine` must execute rules in strict sorted order by priority, guaranteeing 100% reproducible and deterministic execution regardless of module load order or registration sequence.
- **Immutable Rules (No Shared State Mutation)**: Rules are pure evaluation components that must NEVER mutate the shared context object or input record dictionaries directly. Each rule evaluates the context and returns an immutable `RuleResult` containing its financial impact and step-by-step trace explanation. Result consolidation is performed exclusively by the central Conciliation Engine.
- **Rule Conflict Detection & Auditing**: The `RuleEngine` must automatically detect when multiple rules target the same financial attribute. Conflicting rules must never be silently overwritten; the engine must log the conflict in `CalculationTrace`, apply the highest-priority rule, record discarded rules, and provide mathematical and functional justification for the resolution.
- **Explicit Rule Versioning**: Every rule must expose metadata (`rule_id`, `rule_version`, `description`, `priority`). `CalculationTrace` records this metadata to guarantee full historical reproducibility of past conciliation evaluations.
- **Full Calculation Traceability**: Every conciliation calculation must produce a structured evaluation trace detailing: (1) rules evaluated, (2) rule application status, (3) financial impact of each applied rule, and (4) step-by-step mathematical breakdown. This trace forms the data layer for the AI Audit Explanation Engine.
- **Mandatory Regression Report**: Any modification to the conciliation engine must be followed by a comparative audit across all historical stored database comparisons. A formal Regression Report artifact must be generated detailing:
  1. Exactly which comparisons changed status or values.
  2. Which specific infrastructure services were affected.
  3. The mathematical and functional result before vs. after.
  4. The explicit business rule justification for every change.
  Unexplained changes to engine behavior are treated as regressions.
- **Strict Scope Isolation (No Side Effects)**: Special rules must execute exclusively when their specific business conditions evaluate to True. They must never alter standard service calculations when outside their domain scope.
