# Example Generated Output

## Creating Smart Device Asset via Mobile App

### nl_task_title
Creating Smart Device Asset via Mobile App

### nl_task_desc
Purpose: Creating Smart Device Asset via Mobile App
Main Components: User, Mobile App, Backend for Frontend (BFF), Asset Service, Azure AD, Database
Interactions:
1. User Login: User opens the mobile app and authenticates via Azure AD OAuth flow.
2. Device Discovery: User scans for new smart devices in their location.
3. Device Selection: User selects a discovered device (e.g., temperature sensor) to add as an asset.
4. Asset Creation Request: Mobile app sends asset creation request with device details to BFF.
5. Authentication Validation: BFF validates the user's access token with Azure AD.
6. Permission Check: BFF verifies user has permission to create assets in their realm.
7. Asset Type Validation: Asset Service validates the device type and required attributes.
8. Parent Asset Assignment: If user selected a parent location (e.g., Building), Asset Service verifies it exists.
9. Database Storage: Asset Service creates the asset record in the database with all metadata.
10. Success Response: Mobile app displays confirmation with the new asset details.
11. Error Handling: If validation fails or device already exists, appropriate error message shown to user.

### Category
asset-management

### Complexity
medium

### expected_output

```sequenceDiagram
participant User
participant MA as Mobile App
participant BFF as Backend for Frontend
participant AAD as Azure AD
participant AS as Asset Service
participant DB as Database

Note over User: Login to Mobile App
User->>MA: Open app
MA->>BFF: OAuth login redirect
activate BFF
BFF->>AAD: Redirect to Azure AD
deactivate BFF
activate AAD
User->>AAD: Enter credentials
AAD->>AAD: Validate credentials

alt Credentials Valid
    AAD-->>MA: Authorization code
    MA->>BFF: Exchange code for token
    activate BFF
    BFF->>AAD: Request access token
    AAD-->>BFF: Access token
    BFF-->>MA: Access token
    deactivate BFF

    Note over User: Device Discovery
    User->>MA: Scan for devices
    MA->>MA: Bluetooth/WiFi scan
    MA->>User: Display discovered devices

    Note over User: Select Device
    User->>MA: Select temperature sensor
    User->>MA: Select parent location (Building A)

    Note over MA: Create Asset Request
    MA->>BFF: POST /api/asset (with token, device data)
    activate BFF
    BFF->>AAD: Validate access token
    activate AAD

    alt Token Valid
        AAD-->>BFF: Token valid (user info)
        deactivate AAD
        BFF->>BFF: Check create asset permission

        alt Has Permission
            BFF->>AS: Create asset request
            activate AS
            AS->>AS: Validate device type

            alt Device Type Valid
                AS->>DB: Check if device already exists
                activate DB

                alt Device New
                    DB-->>AS: Device not found
                    deactivate DB

                    AS->>DB: Verify parent asset exists
                    activate DB
                    DB-->>AS: Parent asset found
                    deactivate DB

                    AS->>DB: Insert asset record
                    activate DB
                    DB-->>AS: Asset created (ID: 12345)
                    deactivate DB

                    AS-->>BFF: 201 Created (Asset details)
                    deactivate AS
                    BFF-->>MA: 201 Created
                    deactivate BFF
                    MA->>User: Success: Device added as asset

                else Device Exists
                    DB-->>AS: Device already registered
                    deactivate DB
                    AS-->>BFF: 409 Conflict
                    deactivate AS
                    BFF-->>MA: 409 Conflict
                    deactivate BFF
                    MA->>User: Error: Device already exists
                end

            else Invalid Device Type
                AS-->>BFF: 400 Bad Request
                deactivate AS
                BFF-->>MA: 400 Bad Request
                deactivate BFF
                MA->>User: Error: Invalid device type
            end

        else No Permission
            BFF-->>MA: 403 Forbidden
            deactivate BFF
            MA->>User: Error: No permission to create assets
        end

    else Token Invalid
        AAD-->>BFF: 401 Unauthorized
        deactivate AAD
        BFF-->>MA: 401 Unauthorized
        deactivate BFF
        MA->>User: Error: Please login again
    end

else Credentials Invalid
    AAD-->>User: Error: Invalid credentials
end
deactivate AAD
```

---

## Data Format

| Column | Description | Example Length |
|--------|-------------|----------------|
| `nl_task_title` | Short descriptive title | 20-68 chars |
| `nl_task_desc` | Detailed description with purpose, components, and interactions | 346-1.6k chars |
| `input_prompt` | Full MermaidJS generation prompt with guidelines and examples | 3k-4.3k chars |
| `expected_output` | Syntactically correct Mermaid sequence diagram | 422-2.3k chars |
| `category` | Feature category (e.g., asset-management, authentication) | - |
| `complexity` | Task complexity level (low, medium, high) | - |
| `source` | Origin of the example (seed, variation, synthetic) | - |
