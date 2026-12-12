# Knowledge check

### 1. Contoso's security team wants to prevent any new Copilot Studio agents from authenticating to Microsoft services unless they meet specific access conditions. Which Microsoft Entra capability enforces this at sign-in time?

- Microsoft Entra Privileged Identity Management (PIM)
- Microsoft Entra Conditional Access
- Microsoft Entra Identity Protection
- Microsoft Entra access reviews

### 2. A security engineer needs to disable all agents created by a specific AI product in Microsoft Entra Agent ID, without deleting the agent identities. What is the recommended approach?

- Remove the agent's application registration from Microsoft Entra ID
- Create a Conditional Access policy that blocks sign-in for the agent identity
- Revoke the agent's Microsoft Graph API permissions
- Set the agent identity's account enabled property to false in Microsoft Graph

### 3. An administrator at Contoso wants to ensure the Microsoft Entra audit log captures all agent creation events for a specific product. What should the administrator monitor in the audit log?

- The 'Update application' category filtered to the agent product's display name
- The 'Add service principal' operation filtered to the agent product's service
- The 'Add member to role' category filtered to the AI application
- The 'Sign-in' log filtered to non-interactive sign-ins from the agent identity

### 4. A security engineer creates a new Conditional Access policy to block a legacy Copilot Studio agent. What should the engineer do before switching the policy to Enabled?

- Delete the agent's service principal to confirm the policy targets the correct object
- Deploy the policy in report-only mode and review sign-in logs for 24–48 hours
- Apply the policy only to a test tenant to avoid affecting production agents
- Assign the policy to all users first, then narrow the scope to agent identities
