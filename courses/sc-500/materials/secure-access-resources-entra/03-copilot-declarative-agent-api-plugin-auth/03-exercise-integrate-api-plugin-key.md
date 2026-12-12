# Exercise - Integrate an API plugin with an API secured with a key

API plugins for Microsoft 365 Copilot allow you to integrate with APIs secured with a key. You keep the API key secure by registering it in the Teams vault. At runtime, Microsoft 365 Copilot executes your plugin, retrieves the API key from the vault, and uses it to call the API. By following this process, the API key stays secure and is never exposed to the client.
## Create a new project
Start by creating a new API plugin for Microsoft 365 Copilot. Open Visual Studio Code.
In Visual Studio Code:
  1. In the **Activity Bar** (side bar), activate the Microsoft 365 Agents Toolkit extension.
  2. In the **Microsoft 365 Agents Toolkit** extension panel, choose **Create a New App**.
  3. From the list of project templates, choose **Copilot Agent**.
  4. From the list of app features, choose **Declarative Agent**.
  5. Choose the **Add plugin** option.
  6. Choose the **Start with a new API** option.
  7. From the list of authentication types, choose **API Key (Bearer Token Auth)**.
  8. As the programming language, choose **TypeScript**.
  9. Choose a folder to store your project.
  10. Name your project **da-repairs-key**.


Microsoft 365 Agents Toolkit creates a new project that includes a declarative agent, an API plugin, and an API secured with a key.
## Examine the API key authentication configuration
Before you continue, examine the API key authentication configuration in the generated project.
### Examine the API definition
First, have a look at how API key authentication is defined in the API definition.
In Visual Studio Code:
  1. Open the **appPackage/apiSpecificationFile/repair.yml** file. This file contains the OpenAPI definition for the API.
  2. In the **components.securitySchemes** section, notice the **apiKey** property:
yml
Copy

```yml
components:
  securitySchemes:
    apiKey:
      type: http
      scheme: bearer

```

The property defines a security scheme that uses the API key as a bearer token in the authorization request header.
  3. Locate the **paths./repairs.get.security** property. Notice that it references the **apiKey** security scheme.
yml
Copy

```yml
[...]
paths:
  /repairs:
    get:
      operationId: listRepairs
      [...]
      security:
        - apiKey: []
[...] 

```



### Examine the API implementation
Next, see how the API validates the API key on each request.
In Visual Studio Code:
  1. Open the **src/functions/repairs.ts** file.
  2. In the **repairs** handler function, locate the following line which rejects all unauthorized requests:
TypeScript
Copy

```typescript
if (!isApiKeyValid(req)) {
  // Return 401 Unauthorized response.
  return {
    status: 401,
  };
} 

```

  3. The isApiKeyValid function is implemented further in the repairs.ts file:
TypeScript
Copy

```typescript
function isApiKeyValid(req: HttpRequest): boolean {
  const apiKey = req.headers.get("Authorization")?.replace("Bearer ", "").trim();
  return apiKey === process.env.API_KEY;
}

```

The function checks if the authorization header contains a bearer token and compares it against the API key defined in the **API_KEY** environment variable.


This code shows a simplistic implementation of API key security, but it illustrates how API key security works in practice.
### Examine the vault task configuration
In this project, you use Microsoft 365 Agents Toolkit to add the API key to the vault. Microsoft 365 Agents Toolkit registers the API key in the vault using a special task in the project's configuration.
In Visual Studio Code:
  1. Open the **./teampsapp.local.yml** file.
  2. In the **provision** section, locate the **apiKey/register** task.
yml
Copy

```yml
# Register API KEY
- uses: apiKey/register
  with:
    # Name of the API Key
    name: apiKey
    # Value of the API Key
    primaryClientSecret: ${{SECRET_API_KEY}}
    # Teams app ID
    appId: ${{TEAMS_APP_ID}}
    # Path to OpenAPI description document
    apiSpecPath: ./appPackage/apiSpecificationFile/repair.yml
  # Write the registration information of API Key into environment file for
  # the specified environment variable(s).
  writeToEnvironmentFile:
    registrationId: APIKEY_REGISTRATION_ID

```

The task takes the value of the **SECRET_API_KEY** project variable, stored in the **env/.env.local.use** r file and registers it in the vault. Then, it takes the vault entry ID and writes it to the environment file **env/.env.local**. The outcome of this task is an environment variable named **APIKEY_REGISTRATION_ID**. Microsoft 365 Agents Toolkit writes the value of this variable to the **appPackages/ai-plugin.json** file that contains the plugin definition. At runtime, the declarative agent that loads the API plugin, uses this ID to retrieve the API key from the vault, and call the API securely.


## Configure API key for local development
Before you can test the project, you need to define an API key for your API. Then, store the API key in the vault and record the vault entry ID in your API plugin. For local development, store the API key in your project and use Microsoft 365 Agents Toolkit to register it in the vault for you.
In Visual Studio Code:
  1. Open the **Terminal** pane.
  2. In a command line:
    1. Restore project's dependencies, by running `npm install`.
    2. Generate a new API key by running: `npm run keygen`.
    3. Copy the generated key to clipboard.
  3. Open the **env/.env.local.user** file.
  4. Update the **SECRET_API_KEY** property to the newly generated API key. The updated property looks as follows:
text
Copy

```text
SECRET_API_KEY=your_key

```

  5. Save your changes.


Each time you build the project, Microsoft 365 Agents Toolkit automatically updates the API key in the vault and updates your project with vault entry ID.
## Test the declarative agent with the API plugin in Microsoft 365 Copilot
The final step is to test the declarative agent with the API plugin in Microsoft 365 Copilot.
In Visual Studio Code:
  1. In the Activity Bar, activate the **Microsoft 365 Agents Toolkit** extension.
  2. In the **Microsoft 365 Agents Toolkit** extension panel, in the **Accounts** section, be sure you're signed in to your Microsoft 365 tenant with Copilot enabled.
[ ![Screenshot of Microsoft 365 Agents Toolkit showing the status of the connection to Microsoft 365.](./images/3-m365-agents-toolkit-account-9a715134c153.png) ](https://learn.microsoft.com/en-us/training/m365-developer/copilot-declarative-agent-api-plugin-auth/media/3-m365-agents-toolkit-account.png#lightbox)
  3. In the Activity Bar, switch to the Run and Debug view.
  4. From the list of configurations, choose **Debug in Copilot (Edge)** and press the play button to start debugging.
[ ![Screenshot of the debug option in Visual Studio Code.](./images/3-vs-code-debug-a290cb5cd644.png) ](https://learn.microsoft.com/en-us/training/m365-developer/copilot-declarative-agent-api-plugin-auth/media/3-vs-code-debug.png#lightbox)
Visual Studio Code opens a new web browser with Microsoft 365 Copilot. If prompted, sign in with your Microsoft 365 account.


In the web browser:
  1. From the side panel, select the **da-repairs-keylocal** agent.
[ ![Screenshot of the custom agent displayed in Microsoft 365 Copilot.](./images/3-copilot-agent-sidebar-1f9b7f934815.png) ](https://learn.microsoft.com/en-us/training/m365-developer/copilot-declarative-agent-api-plugin-auth/media/3-copilot-agent-sidebar.png#lightbox)
  2. In the prompt text box, type `What repairs are assigned to Karin?` and submit the prompt.
  3. Confirm that you want to send data to the API plugin using the **Always allow** button.
[ ![Screenshot of the prompt to allow sending data to the API.](./images/3-allow-data-892b336e76d9.png) ](https://learn.microsoft.com/en-us/training/m365-developer/copilot-declarative-agent-api-plugin-auth/media/3-allow-data.png#lightbox)
  4. Wait for the agent to respond.
[ ![Screenshot of the response of the custom agent to the user's prompt.](./images/3-copilot-response-cc552be15181.png) ](https://learn.microsoft.com/en-us/training/m365-developer/copilot-declarative-agent-api-plugin-auth/media/3-copilot-response.png#lightbox)


Stop the debugging session in Visual Studio Code when you're done testing.
