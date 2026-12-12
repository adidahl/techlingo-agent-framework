# Knowledge check

Answer the following questions to check your understanding of private endpoint configuration, private DNS integration, Azure Private Link service, and policy-based enforcement of private access adoption.
## Check your knowledge

### 1. Contoso configures a private endpoint for an Azure SQL database but finds that applications continue to resolve the server's public hostname to its public IP address. What is missing from the configuration?

- The private endpoint approval workflow isn't complete—the private endpoint connection is still in a pending state.
- A private DNS zone for `privatelink.database.windows.net` isn't linked to the virtual network, so DNS still resolves to the public IP instead of the private endpoint IP.
- The public network access setting on the Azure SQL server isn't disabled—public access must be removed before the private endpoint activates.

### 2. A penetration tester demonstrates that a stolen Microsoft Entra credential can be used to upload data to a Contoso Storage account directly from the internet, bypassing all corporate network controls. Contoso already has the Storage account firewall set to allow selected networks with specific virtual network service endpoints. This attack still works, why?

- Service endpoints restrict which VNets can reach the Storage account over its public endpoint, but the public endpoint still exists and is reachable from the internet with valid credentials.
- The storage firewall should be set to deny all networks rather than selected networks. Allowing any virtual network keeps the public endpoint open.
- The stolen credential should be revoked through Microsoft Entra to prevent further use. Network controls are secondary to identity controls in this scenario.

### 3. Contoso's security team wants to prevent any new Azure SQL server from being created with public network access enabled, while giving existing noncompliant servers time to be remediated before enforcement. What is the correct sequencing of Azure Policy actions?

- Assign a Deny policy immediately at management group scope, then create remediation tasks for existing servers using the policy's remediation capability.
- Assign the policy in Audit effect first, review the compliance report to identify noncompliant resources, remediate existing servers, then change the policy effect to Deny.
- Use Defender for Cloud recommendations to tag noncompliant servers, then delete and redeploy them with private endpoints enabled.
