# Knowledge check

Check your knowledge with these questions.
## Check your knowledge

### 1. Contoso's AI team deployed a model in Microsoft Foundry and wants to ensure that only internal applications with valid credentials can call the model endpoint. Which AI Gateway capability enforces the requirement that callers present valid credentials before their requests are routed to the model?

- Token rate limiting
- Authentication and authorization controls on the AI Gateway
- Content filtering rules in the model deployment
- Prompt Shield configuration in Microsoft Foundry

### 2. A security engineer wants to use AI Gateway in Microsoft Foundry to enforce fair use across multiple teams that share the same model deployment. Which AI Gateway feature directly addresses this?

- Diagnostic logging
- Route policies
- Token rate limiting
- Managed identity assignment

### 3. After admins deploy AI Gateway in Microsoft Foundry, a security engineer needs to detect if any application is sending an unusually high volume of requests outside business hours. Which capability provides this data?

- Microsoft Purview Audit logs
- AI Gateway diagnostic logging routed to Azure Monitor
- Microsoft Defender for Cloud AI workloads plan alerts
- Microsoft Entra ID sign-in logs filtered to the model endpoint

### 4. A Foundry-deployed agent is generating 50 times its normal model call volume per task. A security engineer needs to identify which specific agent is responsible and revoke its access without disrupting other agents or applications. Which combination of AI Gateway capabilities makes this possible?

- Token rate limiting and route policies
- Per-agent managed identity with a unique client ID logged in GatewayLogs, combined with role assignment revocation
- Diagnostic logging routed to a Storage Account and IP allowlisting
- A shared API key rotated to block all callers, then reissued to unaffected agents
