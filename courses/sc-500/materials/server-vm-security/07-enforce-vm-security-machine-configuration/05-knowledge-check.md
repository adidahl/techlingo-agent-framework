# Module assessment

You explored how Azure Machine Configuration audits OS-level settings and applies approved custom configurations through Azure Policy. Test your understanding of Azure VM prerequisites, audit-only baseline policies, and safe custom configuration deployment.

### 1. A security engineer assigns the 'Windows machines should meet requirements of the Azure compute security baseline' policy. What two components must be present on an Azure VM for Machine Configuration to evaluate its OS settings?

- Azure Monitor agent and a data collection rule
- Azure Machine Configuration extension and system-assigned managed identity
- Microsoft Defender for Endpoint agent and Guest Attestation extension

### 2. After admins author and locally test a custom Azure Machine Configuration package, what is the correct sequence of steps to deploy it using Azure Policy?

- Publish to an accessible HTTPS location, create and import a policy definition referencing the package, then assign the policy
- Upload the ZIP to Azure Key Vault, reference it in an initiative, then deploy through Defender for Cloud
- Commit the package to a repository and wait for Azure Policy to generate and assign a policy automatically

### 3. Contoso has audited its servers with the built-in Azure compute security baseline policies. How should it automatically correct selected organization-approved settings?

- Change the built-in baseline policy effect to DeployIfNotExists
- Test a custom AuditAndSet package, generate an ApplyAndAutoCorrect policy, and remediate eligible existing machines after a pilot
- Use a Deny policy to stop the Windows or Linux service inside the guest
