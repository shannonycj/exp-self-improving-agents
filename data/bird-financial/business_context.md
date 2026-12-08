## Business Context: Retail Banking & Financial Analytics

This database, identified as **"financial,"** represents a comprehensive retail banking system. It tracks the relationships between clients, their financial accounts, and the various products and transactions associated with them. The data is primarily focused on operational banking activities and socio-economic demographic information of the branch locations.

### 1. Scope of Relevant Data
A user's query is considered **relevant** if it pertains to the following functional areas:

* **Customer Profiles:** Information on individual clients, including gender, birth dates, and their assigned branch locations (districts).
* **Account Management:** Data regarding bank accounts, including creation dates, statement frequencies, and ownership structures (Owner vs. Disponent).
* **Financial Products:** Details on issued credit cards (Junior, Classic, Gold) and loan records, including principal amounts, monthly payment schedules, and repayment statuses.
* **Transactions & Cash Flow:** Granular records of all account activities, including deposits, withdrawals, transfers to other banks, and standing orders for recurring payments.
* **Geographic & Socio-Economic Metrics:** Comparative data on various districts, including population statistics, average salary levels, unemployment rates (specifically for 1995-1996), and historical crime rates.

### 2. Operational Entities
The system handles queries involving the following core tables:
* `client`, `account`, `disp`: Customer-to-account relationships.
* `trans`, `order`: Money movement and payment characterizations (e.g., insurance, household, interest).
* `loan`, `card`: Debt and credit product tracking.
* `district`: Environmental and economic context for branches.