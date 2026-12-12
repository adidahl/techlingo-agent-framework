# Connect the Microsoft Entra connector

Gain insights into Microsoft Entra ID by connecting Audit and Sign-in logs to Microsoft Sentinel to gather insights around Microsoft Entra scenarios. You can learn about app usage, conditional access policies, and legacy auth related details using our Sign-in logs. You can get information on your Self-Service Password Reset (SSPR) usage, Microsoft Entra Management activities like user, group, role, and app management in the Audit logs table.
## Install the solution
Start by installing the solution that contains the data connector.
  1. For Microsoft Sentinel in the Azure portal, under **Content management** , select **Content hub**.   
For Microsoft Sentinel in the Defender portal, select **Microsoft Sentinel** > **Content management** > **Content hub**.
  2. Search for and select **Microsoft Entra ID**.
  3. On the right-hand side pane, select **Install**.


## Configure the data connector
After the solution is installed, connect the data connector.
  1. In the Microsoft Sentinel left navigation menu expand **Configuration** , and select **Data connectors**.
  2. Select **Microsoft Entra ID**.
  3. Then select the **Open connector** page on the preview pane.
  4. Mark the checkboxes next to the logs you want to stream into Microsoft Sentinel, and select **Connect**.


![Screenshot of the Microsoft Entra ID data connector page in Microsoft Sentinel, showing log type checkboxes for sign-in and audit logs.](./images/microsoft-entra-id-e911ec76611a.png)
### Available log types
When you configure the connector, you can independently select which log types to stream into Microsoft Sentinel. Each log type writes to a separate Log Analytics table:
Expand table  
| Log type  | Table  |  
| --- | --- |  
| Interactive user sign-in logs  | SigninLogs  |  
| Non-interactive user sign-in logs  | AADNonInteractiveUserSignInLogs  |  
| Service principal sign-in logs  | AADServicePrincipalSignInLogs  |  
| Managed identity sign-in logs  | AADManagedIdentitySignInLogs  |  
| Provisioning logs  | AADProvisioningLogs  |  
| AD FS sign-in logs  | ADFSSignInLogs  |  
| Audit logs  | AuditLogs  |  
Enabling only the log types relevant to your use cases helps manage Log Analytics ingestion costs.
