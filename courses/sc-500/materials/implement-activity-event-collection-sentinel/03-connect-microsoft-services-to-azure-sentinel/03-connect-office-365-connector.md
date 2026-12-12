# Connect the Microsoft 365 connector

The Microsoft 365 connector provides insight into ongoing user activities. You collect data like file downloads, access requests sent, changes to group events, set-mailbox, and details of the user who performed the actions.​
## Install the solution
Start by installing the Microsoft 365 solution that contains the data connector.
  1. For Microsoft Sentinel in the Azure portal, under **Content management** , select **Content hub**.   
For Microsoft Sentinel in the Defender portal, select **Microsoft Sentinel** > **Content management** > **Content hub**.
  2. Search for and select **Microsoft 365**.
  3. On the right-hand side pane, select **Install**.


## Configure the data connector
After the solution is installed, connect the data connector.
  1. In the Microsoft Sentinel left navigation menu expand **Configuration** , and select **Data connectors**.
  2. Select **Microsoft 365**.
  3. Then select the **Open connector page** on the preview pane.
  4. Review the _Description_ and _Data types_ tabs to understand the data that is ingested.
  5. In the **Instructions** tab, verify that you meet the _Prerequisites_.
  6. In the **Instructions** tab, under the section labeled **Configuration** , select the record types to collect and **Apply Changes**.
  7. Wait until validation is complete and the button changes to **Disconnect**.


[ ![Screenshot of the Microsoft 365 data connector page in Microsoft Sentinel, showing the Configuration section with Exchange, SharePoint, and Teams checkboxes.](./images/microsoft-365-614f94d319b0.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/connect-microsoft-services-to-azure-sentinel/media/microsoft-365.png#lightbox)
