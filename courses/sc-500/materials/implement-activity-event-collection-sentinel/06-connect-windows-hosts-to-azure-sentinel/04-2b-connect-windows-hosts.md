# Connect using the Security Events via Legacy Agent Connector

The _Windows Security Events via AMA_ connector lets you stream all security events from the Windows machines connected to your Microsoft Sentinel workspace using the Windows agent. This connection enables you to view dashboards, create custom alerts, and improve investigation. These events give you more insight into your organization’s network and improve your security operation capabilities.
  * All Security Events - All Windows security and AppLocker events.
  * Common - A standard set of events for auditing purposes. A full user audit trail is included in this set. For example, it contains both user sign-in and user sign-out events (event IDs 4624, 4634). There are also auditing actions such as security group changes, key domain controller Kerberos operations, and other types of events in line with accepted best practices.
  * The Common event set can contain some types of events that aren't so common. This is because the main point of the Common set is to reduce the volume of events to a more manageable level while still maintaining full audit trail capability.
  * Minimal - A small set of events that might indicate potential threats. This set doesn't contain a full audit trail. It covers only events that might indicate a successful breach and other significant events with low rates of occurrence. For example, it contains successful and failed user logons (event IDs 4624, 4625). Still, it doesn't contain sign-out information (4634), which, while important for auditing, isn't meaningful for breach detection and has a relatively high volume. Most of this set's data volume comprises sign-in events and process creation events (event ID 4688).
  * Custom - Custom allows you to specify other logs or to filter events using XPath queries.
Note
Query the _SecurityEvents_ table in Microsoft Sentinel _Logs_ to see the events collected by the connector.
  * The _Windows Security Events via AMA_ connector uses Data Collection Rules (DCRs) to define the data to collect, and installs the Azure Monitor Agent (AMA) extension on the selected machines.


[ ![Screenshot of the Security Events Connector Page.](./images/security-events-connector-43f217decaf2.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/connect-windows-hosts-to-azure-sentinel/media/security-events-connector.png#lightbox)
## Connect Azure Windows Virtual Machines
To view the connector page:
  1. Select **Data connectors page**.
  2. Select **Windows Security Events via AMA**.
  3. Then select the **Open connector page** button on the preview pane.
  4. Verify that you have the appropriate permissions as described under Prerequisites.
  5. In the _Configuration_ section, select the **+Create data collection rule** button.
  6. Enter a _Rule name_ , select the appropriate _Subscription_ and _Resource group_ where the data collection rule (DCR) will be created.
  7. Select **Next: Resources**.
  8. Expand your _Subscription_ under _Scope_ on the _Resources_ tab.
Tip
You can expand the whole _Scope_ hierarchy by selecting the ">" before the _Scope_ column.
  9. Expand the resource group, and then select Azure virtual machines.
  10. Select **Next: Collect**.
  11. Review the different Security Event collection option. The default is Keep _All Security Events_.
  12. Select **Next: Review + create**.
  13. Select **Create** to save the Data Collection Rule.
  14. Wait a minute and then select **Refresh** to see the new data collection rule listed.


## Connect non-Azure Windows Machines
In this task, you add an Azure Arc connected, non-Azure Windows virtual machine to Microsoft Sentinel.
Note
The _Windows Security Events via AMA_ data connector requires Azure Arc for non-Azure devices.
To view the connector page:
  1. Select **Data connectors** page.
  2. Select **Windows Security Events via AMA**.
  3. Then select the **Open connector** page on the preview pane.
  4. Verify that you have the appropriate permissions as described under Prerequisites.
  5. In the _Configuration_ section, edit the previously completed _data collection rule_ by selecting the _pencil_ icon.
  6. Expand your _Subscription_ under _Scope_ on the _Resources_ tab.
Tip
You can expand the whole _Scope_ hierarchy by selecting the ">" before the _Scope_ column.
  7. Expand the resource group, and then select Azure virtual machines.
Important
If you don't see any non-Azure Windows machines, open _Azure Arc_ to verify the machines are connected to Azure Arc.
  8. Select **Next: Collect**.
  9. Review the different Security Event collection option. The default is Keep _All Security Events_.
  10. Select **Next: Review + create**.
  11. Select **Create** to save the Data Collection Rule.
  12. Wait a minute and then select **Refresh** to see the new data collection rule listed.
