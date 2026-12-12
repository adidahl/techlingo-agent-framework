# Knowledge check

Answer the following questions to check what your skills about planning, creating, and configuring Microsoft Security Copilot workspaces.
## Check your knowledge

### 1. Your organization needs to ensure that prompts and session data for the compliance team remain within the European Union for regulatory reasons. Which workspace configuration setting addresses this requirement?

- Prompt evaluation location
- Data storage location
- Data sharing preferences
- Capacity resource group location

### 2. You need to assign the SOC team lead permissions to configure plugins and manage user access within the SOC workspace. Which Security Copilot role provides these capabilities?

- Contributor
- Security Administrator
- Owner
- Azure Contributor

### 3. Your organization sets 5 Security Compute Units (SCUs) for the sandbox workspace. During load testing, all SCUs are consumed and operations are throttled. You configured 3 overage units during creation. What happens next?

- Operations continue to be throttled until provisioned capacity is reduced below the limit
- Security Copilot automatically allocates up to 3 extra SCUs on-demand to handle the spike
- The workspace owner receives an alert but no extra capacity is made available
- Users are automatically switched to the default workspace for continued operation

### 4. You assign the Defender XDR agent to the SOC workspace. What must you do before switching the agent assignment to a different workspace?

- Export all session history from the current workspace
- Turn off any scheduled or automatic agent triggers in the current workspace
- Increase the capacity allocation for the destination workspace
- Reassign all users from the source workspace to the destination workspace

### 5. You update provisioned SCU capacity from 3 to 8 units for the compliance workspace. When does the new capacity take effect?

- Immediately upon saving the change
- Within 30 minutes of the change
- At the start of the next billing cycle
- After all users sign out and back in to the workspace
