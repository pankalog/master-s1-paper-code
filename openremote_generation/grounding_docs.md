# OpenRemote Grounding Documentation

## Core Concepts

### Assets, Agents, and Attributes
- **Assets**: The digital representation of a physical object or a logical entity (e.g., a building, a room, a sensor). Assets have attributes.
- **Attributes**: Data points associated with an asset (e.g., temperature, humidity, battery level). Attributes can be read-only (sensors) or read-write (actuators).
- **Agents**: Software components that interface with the physical world or other systems. They communicate with the Manager to update asset attributes.
- **Manager**: The central component that maintains the state of all assets, handles API requests, and executes rules.

### Rules Engine
- **When-Then Rules**: Simple Event-Condition-Action rules. "When attribute X changes to Y, then do Z."
- **Flow Rules**: Visual programming for rules. Allows for complex logic, delays, and state checks.
- **Groovy Rules**: Script-based rules using the Groovy language. Provides full flexibility for advanced logic, calculations, and integrations.

### Manager API
- **REST API**: The primary interface for external applications and the UI.
- **Authentication**: Uses OAuth2/OIDC via Keycloak. Requests must include a Bearer token.
- **WebSocket**: Provides real-time event streams for asset updates.

### Multi-Tenancy
- **Realms**: OpenRemote supports multi-tenancy through Realms. Each realm has its own users, assets, and rules.
- **Keycloak**: Handles identity and access management for all realms.

### Provisioning
- **Auto-Provisioning**: Gateways and Agents can automatically create assets in the Manager when new devices are discovered.
- **Manager UI**: Allows manual creation and configuration of assets and rules.

