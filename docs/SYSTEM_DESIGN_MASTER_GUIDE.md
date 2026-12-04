# System Design Master Guide

A practical, technology-neutral guide for taking an application from an initial
idea through design, implementation, verification, deployment, and maintenance.
Adapt the depth of each step to the size and risk of the project.

## High-level system architecture

```mermaid
flowchart LR
    People[Users and external clients] --> Interface[Web, mobile, or other interface]
    Interface --> Edge[API edge: routing, TLS, rate limits]
    Edge --> App[Application services and domain logic]
    App --> Identity[Identity provider]
    App --> Data[(Database)]
    App --> Files[(Object or file storage)]
    App --> Queue[Message queue]
    Queue --> Worker[Background workers]
    Worker --> Data
    Worker --> Providers[External services]
    App --> Providers

    subgraph CrossCutting[Cross-cutting concerns]
        Security[Security and access control]
        Observability[Logs, metrics, traces, and alerts]
        Config[Configuration and secrets]
    end

    Security -. applies to .-> Edge
    Security -. applies to .-> App
    Observability -. monitors .-> Edge
    Observability -. monitors .-> App
    Observability -. monitors .-> Worker
    Config -. configures .-> App
    Config -. configures .-> Worker
```

This is a conceptual view, not a required deployment topology. Small systems
may combine several boxes in one application; split components only when a
clear requirement justifies the added complexity.

## 1. Understand the problem

Before choosing a stack or drawing components:

- Identify users, stakeholders, and the outcomes they need.
- List the core user journeys and system behaviors.
- Define what is in scope and explicitly note what is out of scope.
- Capture constraints: deadline, budget, platform, existing systems, privacy,
  compliance, and team experience.
- Separate functional requirements (what it does) from quality attributes
  (security, performance, availability, usability, maintainability).
- Turn vague requirements into observable acceptance criteria.

Ask questions when requirements have materially different interpretations.
Record assumptions when they are safe to make, and confirm assumptions that
would change the architecture or user experience.

## 2. Define behavior and boundaries

Describe how the system behaves before deciding how it is implemented:

- Map the main workflows, actors, inputs, outputs, and failure paths.
- Identify system boundaries and external dependencies.
- Define ownership of data and responsibilities for each component.
- Identify authorization rules and trust boundaries early.
- Specify expected behavior for invalid input, missing resources, conflicts,
  and dependency failures.
- Decide what must be synchronous and what can happen asynchronously.

Use lightweight diagrams or tables when they clarify flow, ownership, or
interactions. Keep them consistent with the implementation.

## 3. Choose an architecture deliberately

Select the simplest architecture that meets current requirements while leaving
reasonable room for likely change.

- Start with a clear component and responsibility breakdown.
- Prefer a modular monolith until independent scaling, ownership, or deployment
  requirements justify distributed services.
- Draw dependencies in one direction where practical; avoid circular ownership.
- Define contracts between components and external systems.
- Document important decisions and trade-offs, not every implementation detail.
- Consider operational complexity, failure isolation, and observability alongside
  feature requirements.

For each significant choice, note the alternatives, why the selected option
fits, and what future condition might justify revisiting it.

## 4. Model data and persistence

Design storage around access patterns and invariants, not just nouns in the
requirements:

- Identify entities, relationships, ownership, and lifecycle.
- Define each stored field's type, requiredness, validation, and meaning.
- Decide which values are source-of-truth data versus derived or cached values.
- Specify keys, uniqueness, indexes, query patterns, and transaction needs.
- Define referential behavior: what happens when related records change or are
  deleted.
- Plan migrations, seeding, and recovery where applicable.
- Avoid storing values that can be safely derived, especially duplicated URLs
  or mutable data owned by another system.
- Keep secrets and unnecessary sensitive data out of the database.

Review the model against every read and write operation. A model that supports
creation but not required listing, pagination, cleanup, or authorization checks
is incomplete.

## 5. Design APIs and integrations

Treat an API as a stable contract for clients and operators:

- Choose resource names and operations that reflect the domain.
- Define request and response schemas, field types, required fields, and
  validation rules.
- Use HTTP methods and status codes consistently.
- Specify authentication separately from authorization; state which roles or
  resource owners can perform each operation.
- Return predictable error shapes and meaningful status codes.
- Define pagination, filtering, sorting, and limits explicitly.
- Consider idempotency, retries, concurrency, and duplicate requests.
- Version contracts when a breaking change is unavoidable.
- Document representative success and failure examples.

For each endpoint, review the contract from a client perspective: what can the
caller send, what can it receive, and how can it distinguish success, invalid
input, lack of permission, missing data, and dependency failure?

### Integrating external services

- Keep service credentials in a secret manager or protected runtime
  configuration, not source code or committed environment files.
- Use least-privilege identities and scoped credentials.
- Define timeouts, retry limits, and error mapping.
- Avoid leaking upstream credentials, internal errors, or sensitive payloads in
  client responses and logs.
- Test external-service behavior at two levels: isolated tests with controlled
  fakes, and a small set of real integration checks in a safe environment.

## 6. Build security and privacy in

Security is a design concern, not a final checklist:

- Identify assets, actors, trust boundaries, and likely abuse cases.
- Authenticate identities and validate authorization on every protected
  operation, including object-level access.
- Validate and constrain input at the boundary; encode output appropriately.
- Protect secrets, tokens, personal data, and uploaded files.
- Apply least privilege to users, service accounts, storage, and deployment.
- Use secure transport and appropriate storage/access controls.
- Avoid exposing stack traces, credentials, internal IDs, or unnecessary user
  data.
- Define retention, deletion, audit, and incident-response expectations for
  sensitive data.

Review security-sensitive routes and configuration changes before deployment,
and verify that secrets and local-only files are excluded from build artifacts.

## 7. Implement incrementally

Build in vertical slices that deliver testable behavior:

1. Establish project structure, configuration, and a runnable baseline.
2. Implement a small end-to-end path through the relevant layers.
3. Add validation, authorization, error handling, and edge cases.
4. Add related tests and documentation with each slice.
5. Integrate and verify before expanding to the next behavior.

Prefer clear, direct code and shared helpers where they eliminate real
duplication. Avoid speculative abstractions. Keep configuration explicit,
typed, and validated at startup. Make failures visible instead of hiding them
behind silent defaults.

## 8. Test the behavior that matters

Use layers of testing, each with a clear purpose:

- **Unit tests:** deterministic business rules, validation, and error mapping.
- **Component/API tests:** request parsing, responses, status codes, and
  authorization behavior.
- **Integration tests:** real database, storage, identity, or messaging
  interactions in a controlled environment.
- **End-to-end tests:** important user journeys through deployed components.

For each requirement, test the expected success path and meaningful failure
paths. Include boundary conditions, invalid inputs, permission differences,
and relationships between resources. Keep test data isolated and know whether
tests create persistent state. Avoid destructive cleanup of shared environments
unless it is explicitly safe and approved.

Passing unit tests do not establish that production configuration or external
services work. Conversely, a failed client-side fixture or local tool setup
does not prove the deployed service is broken; identify which layer failed
before drawing conclusions.

## 9. Deploy and operate responsibly

Before deployment:

- Separate local, test, and production configuration.
- Check required settings and permissions.
- Exclude credentials, virtual environments, caches, fixtures, and unrelated
  files from deployment packages.
- Use repeatable deployment steps and review the exact target project, region,
  and service.
- Understand whether a change affects only a client/test asset or the deployed
  application; redeploy only when deployed code or configuration changes.

After deployment:

- Verify health and a small set of real workflows against the deployed URL.
- Check logs, error rates, latency, and dependency health.
- Have a rollback or mitigation path for risky releases.
- Track resource usage, backups, retention, and operational ownership.

## 10. Document and hand off

Maintain concise, useful documentation:

- What the system does and its important boundaries.
- How to configure and run it safely.
- How to test, deploy, and verify it.
- The data model and API contracts.
- External resources and where their management consoles live.
- Known limitations, operational risks, and handoff steps.

Keep documentation aligned with the actual system. Do not put credentials in
documentation, screenshots, example commands, or submission artifacts unless
the delivery explicitly requires a protected credential and the destination is
appropriate.

## Opinion: API design and build

My general recommendation is to design the API contract before implementing
routes, then build and verify it one vertical slice at a time. This makes
resource shapes, status codes, validation, authorization, and error behavior
reviewable before they become scattered across handlers.

The most useful lesson from coursework projects like this is that correctness
is end-to-end: a route can be locally correct yet fail in deployment because
of identity configuration, permissions, storage, or a client-side test fixture.
So I recommend pairing focused unit tests with a small number of deployed
integration checks, and diagnosing failures at the layer where they occur.

For small course and portfolio applications, I would favor a simple REST API
with explicit resource-oriented routes, consistent JSON responses, role and
ownership checks at the boundary, and a data model shaped around the required
queries. I would avoid adding service layers, caching, or distributed
architecture until a concrete requirement justifies their operational cost.
Keep secrets external to source control, make deployment repeatable, and
document how to reproduce the key checks. These habits provide strong
reliability without overengineering.

## Final review checklist

- [ ] Requirements and acceptance criteria are clear.
- [ ] Component responsibilities and external dependencies are understood.
- [ ] Data model supports all required queries, relationships, and cleanup.
- [ ] API schemas, status codes, errors, pagination, and access rules are
  documented and consistent.
- [ ] Secrets and sensitive data are protected at rest, in transit, and in
  deployment configuration.
- [ ] Unit, integration, and deployed checks cover the risks appropriate to the
  project.
- [ ] Deployment artifacts exclude local-only files and credentials.
- [ ] Operational behavior, logs, rollback, and ownership are understood.
- [ ] Documentation matches what is actually deployed.

## Core components of a system design

A complete design considers these parts and how they fit together:

- **Problem and requirements:** goals, scope, constraints, assumptions, and
  measurable acceptance criteria.
- **Users and workflows:** actors, use cases, inputs, outputs, and failure
  paths.
- **Architecture and responsibilities:** components, boundaries, dependencies,
  and important trade-offs.
- **Interfaces and APIs:** contracts, validation, errors, access rules, and
  compatibility.
- **Data and storage:** entities, relationships, queries, consistency,
  lifecycle, and retention.
- **Security and privacy:** identity, authorization, secrets, sensitive data,
  and threat mitigations.
- **Integrations and asynchronous work:** external services, queues, retries,
  timeouts, and idempotency.
- **Infrastructure and delivery:** environments, configuration, deployment,
  scaling, and recovery.
- **Verification and quality:** test strategy, expected behavior, performance,
  and reliability targets.
- **Operations:** logging, metrics, tracing, alerts, ownership, incident
  response, and cost.
- **Documentation and evolution:** rationale, runbooks, known limits, and
  conditions for revisiting decisions.
