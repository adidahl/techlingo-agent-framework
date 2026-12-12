# Knowledge check

Answer the following questions to check your understanding of managing certificates and enabling audit logging in Azure Key Vault.
## Check your knowledge

### 1. Contoso Health needs Transport Layer Security (TLS) certificates for a public-facing patient portal to autorenew before expiry without manual intervention. The renewed certificates must be trusted by public browsers. Which Key Vault configuration achieves the goal?

- Configure a self-signed issuer and enable a notify lifetime action.
- Configure a DigiCert or GlobalSign issuer object and set an auto-Renew lifetime action in the certificate policy.
- Set the certificate's Enabled attribute to true at 80% of its lifetime.
- Configure the certificate as exportable in the certificate policy.

### 2. A security engineer creates a Log Analytics alert rule to detect Key Vault access failures. After admins deployed the rule, the alert never fires despite repeated authentication errors. What configuration step was most likely missed?

- Assigning the Key Vault Administrator role to the Log Analytics workspace.
- Enabling Microsoft Defender for Key Vault on the subscription.
- Enabling the AuditEvent diagnostic setting on the Key Vault and configuring Log Analytics as the destination.
- Configuring certificate contacts on the Key Vault.

### 3. A security engineer needs an evidence trail of every operation performed on Azure Key Vault—including who accessed a secret, the timestamp, and whether the access succeeded. Which configuration produces this record?

- Enable Microsoft Defender for Key Vault.
- Configure a resource lock on the Key Vault.
- Configure an Azure Policy assignment to audit Key Vault access.
- Enable the AuditEvent diagnostic category and send logs to a Log Analytics workspace.

### 4. A secret rotation function needs to trigger immediately when a new secret version is created in Azure Key Vault—without waiting for diagnostic log ingestion. Which mechanism should the security engineer configure?

- A Log Analytics alert rule that queries for SecretSet operations in the AuditEvent log.
- An Azure Event Grid subscription on the Key Vault for the Microsoft.KeyVault.SecretNewVersionCreated event type.
- A certificate contact registered on the Key Vault.
- Enabling Microsoft Defender for Key Vault and configuring an alert suppression rule.
