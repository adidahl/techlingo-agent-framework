# Knowledge check

Check your knowledge of custom log tables, data retention tiers, and Microsoft Purview Audit integration in Microsoft Sentinel.
## Check your knowledge

### 1. A security engineer creates a custom table named `TradingEvents` in the Microsoft Sentinel workspace to store events from a proprietary trading system using the Logs Ingestion API. What is the full table name that appears in the workspace?

- TradingEvents_CL
- TradingEvents_LOG
- TradingEvents
- TradingEvents_RAW

### 2. Contoso Financial Services must retain security logs for seven years for SOX compliance while keeping the last 90 days immediately queryable for active investigations. Which table retention configuration achieves both requirements at the lowest cost?

- Set Analytics tier interactive retention to 90 days and total retention to 2,555 days (approximately seven years) using the Archive tier
- Set the Log Analytics workspace default retention to seven years for all tables
- Export logs to Azure Blob Storage after 90 days and delete from Microsoft Sentinel
- Configure a Basic tier table with 90-day retention

### 3. Which permission is required to search Microsoft Purview Audit logs in the Microsoft Defender XDR portal?

- View-Only Audit Logs role in Microsoft Purview or Exchange Online
- Microsoft Sentinel Contributor role on the Microsoft Sentinel workspace
- Security Reader role in Microsoft Entra ID
- Log Analytics Contributor role on the Log Analytics workspace
