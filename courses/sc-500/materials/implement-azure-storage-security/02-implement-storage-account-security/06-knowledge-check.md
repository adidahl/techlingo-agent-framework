# Knowledge check

Check your learning with these questions.
## Check your knowledge

### 1. A security team disables Shared Key authorization on a storage account. Which type of shared access signature continues to work after this change?

- Service SAS signed with the storage account key
- Account SAS signed with the storage account key
- User delegation SAS signed with Microsoft Entra credentials
- Connection string containing the account access key

### 2. An AI agent running in Azure Functions needs read-only access to a blob container. Which authorization approach does Microsoft recommend for Azure-hosted AI workloads?

- Store a SAS token in Azure Functions application settings and pass it with each request
- Embed the storage account access key in the Function App environment variables
- Assign the Function App a managed identity with the Storage Blob Data Reader role
- Enable anonymous read access on the blob container

### 3. A service SAS token associated with a stored access policy is compromised. What is the fastest way to revoke access for all clients using this SAS?

- Wait for the SAS token expiry time to pass
- Delete or modify the stored access policy associated with the SAS
- Rotate the storage account access keys
- Disable the storage account in the Azure portal
