# CoopGuard — Project Overview and Technical Context

## 1. Project Identity

**Project Name:** CoopGuard  
**Product Type:** Multi-Tenant Cooperative Management SaaS  
**Primary Market:** Rwanda, with potential for international expansion.  
**Architecture:** Modular Monolith  
**Backend:** Python 3.13, Django 5.2, Django REST Framework  
**Database:** PostgreSQL

CoopGuard is a comprehensive cooperative management platform designed to digitize, automate and improve the management of cooperatives.

It provides a centralized system for managing cooperative members, financial activities, accounting, governance, operations, communication and reporting.

CoopGuard is not exclusively designed for SACCOs. It supports different cooperative structures, including savings and loan cooperatives, agricultural cooperatives, fishing cooperatives and other member-owned organizations.

The platform should be configurable enough to support different cooperative business models without requiring a separate application for each cooperative type.

## 2. The Problem CoopGuard Solves

Many cooperatives still depend on paper records, spreadsheets and manual processes to manage their activities.

This creates problems such as:

- Lost or incomplete financial records.
- Difficulties tracking member savings and shares.
- Errors in interest, loan and penalty calculations.
- Limited transparency regarding cooperative finances.
- Poor accountability and weak audit trails.
- Difficulties managing membership and leadership changes.
- Delayed financial reports.
- Disputes between cooperative leaders and members.
- Limited access to accurate information about cooperative performance.

CoopGuard aims to replace fragmented manual processes with a secure, centralized and auditable digital management system.

## 3. Main Objectives

CoopGuard must:

1. Digitize cooperative management and recordkeeping.
2. Improve transparency and accountability.
3. Maintain accurate financial and operational records.
4. Provide members with visibility into their cooperative activities according to their permissions.
5. Automate financial calculations and business workflows.
6. Maintain reliable historical records.
7. Prevent unauthorized access to cooperative information.
8. Support multiple cooperatives within one SaaS platform.
9. Provide accurate reporting and financial reconciliation.
10. Support future expansion without compromising data integrity.

## 4. Supported Cooperative Users and Roles

CoopGuard has two main authorization levels.

### A. Platform-Level Users

These users operate and support the CoopGuard SaaS platform.

- Platform Manager: manages the overall platform.
- Platform Support: provides authorized technical and operational assistance to cooperatives.

Platform Support must not automatically have unrestricted access to cooperative information. Access must be explicitly granted, permission-scoped, time-limited and auditable.

### B. Cooperative-Level Users

These users operate within an individual cooperative.

- Cooperative Admin: manages authorized cooperative operations and configurations.
- Cooperative Secretary: handles membership administration, records and delegated administrative activities.
- Cooperative Member: accesses their own information and other cooperative information explicitly made available to them.

Roles and permissions must be configurable and enforced consistently across APIs and domain services.

## 5. Main Business Modules

CoopGuard is composed of independently organized business domains.

### 5.1 Cooperative Registry

Manages cooperative registration and identity.

Includes:
- Cooperative name and description.
- Unique registration number.
- Contact information.
- Location and address.
- Logo and relevant documents.
- Establishment date.
- Cooperative status and lifecycle.
- Cooperative configuration.

The cooperative is the root tenant of the platform.

### 5.2 Identity and Membership

Manages global user identity, cooperative-specific member profiles and formal membership records.

Important identity rules:

- A person has one global login identity.
- A person can participate in multiple cooperatives.
- Each cooperative maintains its own member profile for that person.
- Membership is represented through formal membership episodes.
- One active membership episode is allowed per member profile within a cooperative.
- Rejoining creates a new membership episode using the existing member profile.
- Previous membership history must never be overwritten.
- Member financial and operational history must remain traceable.

Membership lifecycle includes pending, active, suspended and terminated states, with authorized transitions and historical records.

### 5.3 Savings Management

Manages member savings activities.

Includes:
- Savings products and accounts.
- Deposits.
- Withdrawals.
- Transfers.
- Savings balances.
- Interest calculations where applicable.
- Adjustments.
- Statements.
- Transaction history.

Financial transactions must be recorded accurately and linked to their corresponding accounting entries.

### 5.4 Shares Management

Manages cooperative ownership and member shares.

Includes:
- Share classes and products.
- Share purchases.
- Share transfers.
- Share redemptions.
- Share certificates.
- Share valuations.
- Adjustments.
- Ownership history.

Share ownership changes must be authorized and historically traceable.

### 5.5 Loans Management

Manages cooperative lending activities.

Includes:
- Loan products.
- Loan applications.
- Eligibility and assessment.
- Loan approval workflows.
- Loan disbursement.
- Repayment schedules.
- Repayments.
- Guarantors.
- Collateral references.
- Interest calculations.
- Loan restructuring.
- Early repayment.
- Overdue loans and penalties.

Loan operations must preserve financial accuracy and support concurrent transactions safely.

### 5.6 Penalties Management

Manages cooperative penalties and related financial obligations.

Includes:
- Penalty categories.
- Penalty rules.
- Penalty assessments.
- Penalty payments.
- Waivers.
- Adjustments.
- Penalty history.
- Reporting.

Penalty changes and waivers require appropriate authorization and audit records.

### 5.7 Central Accounting

CoopGuard uses a central general ledger supported by module-level financial subledgers.

Accounting includes:
- Chart of accounts.
- Accounting periods.
- Journal entries.
- Journal lines.
- Debit and credit validation.
- Financial posting.
- Reversals.
- Financial statements.
- Reconciliation.

Savings, shares, loans and penalties own their respective business transactions and subledger records. The accounting domain owns the central general ledger and posting rules.

Posted journals are immutable. Corrections must be performed through reversal and replacement entries rather than editing or deleting posted financial records.

A financial source transaction and its accounting posting must commit within the same database transaction.

### 5.8 Attendance Management

Includes:
- Attendance sessions.
- Attendance categories.
- Member attendance records.
- Present, absent, excused and late statuses.
- Attendance adjustments.
- Attendance history.
- Integration with approved penalty and eligibility rules.

### 5.9 Inventory Management

Supports cooperatives that manage physical resources, agricultural inputs, fishing equipment, products, warehouses and other inventory.

Includes:
- Inventory categories.
- Items and units of measurement.
- Warehouses.
- Stock balances.
- Stock movements.
- Purchases and suppliers.
- Goods receipts.
- Transfers.
- Issues and adjustments.
- Inventory history.

Inventory must support controlled stock movements and concurrent balance updates.

### 5.10 Governance and Administration

Includes:
- Departments.
- Committees.
- Leadership positions.
- Member assignments.
- Leadership terms.
- Meetings and decisions.
- Delegations.
- Governance history.

Historical leadership and governance records must be preserved.

### 5.11 Communication and Chat

Includes:
- Conversations.
- Participants.
- Messages.
- Attachments.
- Announcements.
- Read receipts.

Conversation access must be independently authorized. Cooperative membership alone must not automatically grant access to every conversation.

### 5.12 Workflow and Approvals

Provides configurable workflows for operations such as:

- Membership approval.
- Loan approval.
- Withdrawal approval.
- Share redemption approval.
- Penalty waiver approval.
- Financial adjustments.

Workflows must preserve approval history, enforce permissions and support separation of duties.

## 6. Approved Technical Architecture

CoopGuard uses a modular monolith.

This means the system is developed as one deployable Django application with independently organized business domains and well-defined responsibilities.

Do not introduce microservices without an explicit architectural decision.

### Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.13 |
| Backend framework | Django 5.2 |
| API framework | Django REST Framework |
| Database | PostgreSQL |
| Database security | PostgreSQL Row-Level Security |
| Authentication | Django authentication with a custom user model |
| Authorization | Role-based permissions and cooperative-specific access control |
| Architecture | Modular monolith |
| Financial calculations | Python Decimal |
| Database migrations | Django migrations with custom PostgreSQL SQL where necessary |

## 7. Multi-Tenant Database Architecture

This is one of the most important architectural requirements.

CoopGuard uses:

**One shared PostgreSQL database with shared tenant tables.**

Each cooperative is a tenant.

We do not initially use:
- A separate database for every cooperative.
- A separate PostgreSQL schema for every cooperative.

Tenant-owned business records must contain a non-null cooperative identifier.

### Required Security Mechanisms

Tenant isolation must be enforced through multiple layers:

1. Application-level tenant resolution.
2. Cooperative-specific authorization.
3. Explicit tenant-scoped ORM queries.
4. PostgreSQL Row-Level Security.
5. Composite foreign keys to prevent cross-tenant relationships.
6. Restricted database runtime roles.
7. Transaction-bound tenant context.
8. Automated adversarial tenant-isolation tests.

Never rely exclusively on application filters such as `filter(cooperative_id=...)`.

Never assume that knowing a cooperative ID, member ID or transaction ID grants access.

A user must not be able to access another cooperative's information by manipulating URLs, API parameters, object IDs or request payloads.

Global identity records are not tenant-owned. Cooperative-specific member profiles, membership records, financial transactions and other business records are tenant-owned.

### Database Roles

Use separate database roles for:

- Schema migrations and controlled database administration.
- Normal application runtime.

The runtime database role must not be a superuser, must not have BYPASSRLS and must not own protected tables.

## 8. Tenant Request Lifecycle

The system must establish tenant context through a controlled process:

1. Authenticate the global user.
2. Resolve the selected cooperative.
3. Validate the user's cooperative membership or authorized platform-level access.
4. Resolve cooperative-specific permissions.
5. Create an authorized TenantContext.
6. Start a TenantUnitOfWork and database transaction.
7. Set the PostgreSQL transaction-local tenant identifier.
8. Execute authorized domain operations.
9. Commit or roll back the transaction.
10. Restore and clear execution-local tenant context.

TenantResolver, CooperativeAuthorizationService and TenantUnitOfWork must have separate responsibilities.

A Python ContextVar is useful for execution-local state but is not itself a security boundary.

PostgreSQL RLS must independently enforce tenant isolation.

Background jobs must establish a fresh tenant context rather than inheriting mutable request context.

## 9. Financial Policy Defaults

Initial cooperative financial defaults:

- Base currency: Rwandan Franc (RWF).
- Internal monetary precision: Decimal with two decimal places.
- Rounding: half-up, with display rules configurable for whole RWF amounts.
- Savings interest: disabled by default; configurable per product.
- Withdrawals: limited by available balance and applicable cooperative approval rules.
- Shares: controlled purchases, authorized transfers and policy-governed redemptions.
- Loans: reducing-balance interest method by default.
- Repayment allocation: penalties, accrued interest, fees and principal, in that order.
- Penalties: configurable rules with authorized waivers and adjustments.
- Product-level overrides: allowed only through explicitly configured, authorized and versioned policies.

Historical transactions must retain the financial rules and policy versions applicable when they were created.

## 10. Financial Integrity Requirements

Financial integrity is critical.

The system must:

- Use Decimal instead of floating-point arithmetic for money.
- Validate debit and credit balances.
- Preserve immutable posted journals.
- Support reversal entries.
- Prevent duplicate financial transactions.
- Use database transactions for financial operations.
- Implement appropriate row-level locking and concurrency controls.
- Prevent unauthorized withdrawals and repayments.
- Maintain reliable transaction histories.
- Reconcile financial subledgers against the general ledger.
- Preserve audit records for financial changes.

Never silently modify financial balances to correct discrepancies.

## 11. Domain Ownership and Dependencies

Each business domain owns its models, business rules, services, selectors and migrations.

Examples:

- Savings owns savings accounts and savings transactions.
- Shares owns share ownership and share transactions.
- Loans owns loan accounts, disbursements and repayments.
- Penalties owns penalty assessments and adjustments.
- Accounting owns journals, chart of accounts and accounting periods.
- Membership owns member profiles and membership episodes.
- Identity owns global user identity and authentication.

One domain must not directly modify another domain's records.

Cross-domain operations must use clearly defined service contracts and, where appropriate, domain events.

Financial domain operations must integrate with accounting without bypassing atomic transaction requirements.

## 12. Infrastructure and Data Governance

The architecture must eventually provide:

- Persistent idempotency for financial requests.
- Transactional outbox for reliable event delivery.
- Background task processing with explicit tenant context.
- Centralized and tamper-resistant audit records.
- Financial reconciliation jobs.
- Tenant-safe caching.
- Private file storage and authorized file access.
- Data classification.
- Tenant data export and deletion policies.
- Cooperative lifecycle management.
- Backup and recovery procedures.
- Monitoring and operational alerts.

Financial and audit history must not be deleted through blanket cooperative cascade deletion.

## 13. API Architecture

All API endpoints must be organized by business domain.

Use versioned API routes, for example:

`/api/v1/membership/`

`/api/v1/savings/`

`/api/v1/shares/`

`/api/v1/loans/`

`/api/v1/accounting/`

Each domain owns its URL configuration.

The project-level URL configuration aggregates domain routes.

Views and serializers handle HTTP concerns. Business rules belong in domain services. Database access must respect tenant boundaries.

Define consistent API error responses for authentication, authorization, validation, missing resources, business-rule violations, concurrency conflicts and internal errors.

Never expose cross-tenant resource existence, SQL errors, stack traces or sensitive implementation details.

## 14. Development and Implementation Principles

All implementation must follow these principles:

1. Security first.
2. Database integrity before convenience.
3. Clear domain ownership.
4. Minimal and meaningful abstraction.
5. Reusable services where reuse is justified.
6. Explicit transaction boundaries.
7. Strong tenant isolation.
8. Maintainable Django code.
9. Automated tests for important business rules.
10. No unnecessary microservices or premature complexity.

Avoid:
- Putting all business logic inside views.
- Large service classes that manage unrelated domains.
- Duplicating authorization logic.
- Creating unnecessary folders and abstractions.
- Direct cross-domain database manipulation.
- Floating-point financial calculations.
- Unrestricted database access.
- Excessive console or application logging.
- Hardcoded secrets.
- Unapproved architectural changes.
- Placeholder implementations presented as complete functionality.

## 15. AI Development Instructions

Any AI assistant contributing to CoopGuard must first inspect the existing repository and architecture documentation.

It must:

1. Understand the existing implementation before suggesting changes.
2. Preserve previously approved architecture decisions.
3. Identify weaknesses and explain their impact.
4. Avoid assuming that undocumented models or fields exist.
5. Avoid creating duplicate files or services.
6. Provide complete implementation code when asked.
7. Specify exact file paths for changes.
8. Include migrations when database changes are required.
9. Write automated tests for implemented behavior.
10. Test PostgreSQL-specific features against PostgreSQL, not SQLite substitutes.
11. Report exactly which tests were executed and their results.
12. Identify unresolved architectural decisions.
13. Never claim that functionality or tests are complete without evidence.

Major architectural changes require explicit approval.

Implement one approved phase at a time. Do not proceed to the next phase without approval.

## 16. Current Development Roadmap

The implementation is divided into controlled phases:

- Phase 0: Architecture inspection, validation and approval.
- Phase 1: PostgreSQL and tenant security foundation.
- Phase 2: Identity, cooperative registry, membership and authorization.
- Phase 3: Central accounting foundation.
- Phase 4: Savings, shares, loans and penalties.
- Phase 5: Infrastructure, audit, automation and data governance.
- Phase 6: Attendance, inventory, governance, communication and workflows.
- Phase 7: Reporting, production readiness, monitoring, backup and recovery.

Every phase must have documented acceptance criteria, migrations, security tests and implementation reports.

## 17. Final Product Vision

CoopGuard should become a reliable digital operating system for cooperatives.

It should provide cooperative leaders with accurate operational and financial management tools, members with greater transparency into their cooperative activities, and platform administrators with secure tools to operate and support the SaaS ecosystem.

The most important architectural principle is:

**Every cooperative owns its business data, every financial operation must be traceable, and no cooperative must ever gain unauthorized access to another cooperative's information.**

All future technical decisions must support this vision.