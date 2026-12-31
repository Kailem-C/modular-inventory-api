# Architecture

```mermaid
flowchart TD
    C[Local client] --> H[HTTP adapter]
    H --> A[Token verifier]
    H --> S[Inventory service]
    S --> D[Domain validation]
    S --> R[Repository port]
    T[SQLite adapter] -. implements .-> R
    T --> DB[(SQLite + versioned migrations)]
    M[Composition root] --> H
    M --> T
    M --> A
```

The domain and application import no HTTP or persistence modules. The server translates HTTP into application calls; the SQLite adapter encapsulates transaction and query details. The composition root wires implementations together. The repository port is the only application-to-storage interface.

## Change isolation demonstration

A future migration from SQLite to a different persistence mechanism requires a new adapter implementing the same repository port; neither HTTP routing nor domain validation should need to change. `tests/test_module_change.py` substitutes a fictional adapter and asserts successful creation, listing, and invariant rejection. The real HTTP and SQLite tests demonstrate the current implementation independently. A production replacement would also require contract tests for every method, transaction semantics and actual database concurrency.

## Request lifecycle

1. HTTP adapter validates bearer-token syntax and role.
2. Framing and body checks reject ambiguous/oversized requests.
3. Service validates business data.
4. Adapter binds parameters and commits a transaction.
5. HTTP translates domain results or errors into bounded, non-caching JSON.
