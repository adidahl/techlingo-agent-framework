# Module assessment

Contoso Ltd. is developing an internal AI assistant using **Microsoft Foundry**. The assistant generates text responses for customer support teams and draws from internal product data to answer questions accurately. Before deployment, the information security administrator must configure and validate guardrails to prevent unsafe, ungrounded, or policy-violating responses. The goal is to balance safety and usability while ensuring that sensitive data is never exposed through prompts or model outputs.
## Check your knowledge

### 1. The administrator wants to see how Microsoft Foundry's built-in protections handle potentially harmful or ungrounded content before creating custom configurations. Which workspace feature should they use?

- Model catalog
- Try it out
- Deployments
- Activity log

### 2. During testing, the administrator notices that users occasionally include internal code names and credentials in prompts. Which feature can block these terms before they reach the model?

- Groundedness detection
- Content filter
- Blocklist
- Protected-material detection

### 3. After deployment, the administrator wants to ensure that the model doesn't return copyrighted or non-Microsoft code. Which control should be enabled in the output filter?

- Prompt Shields
- Blocklist
- Moderation categories
- Protected-material detection

### 4. The administrator receives feedback that some harmless prompts are being blocked. To improve usability, what is the best way to adjust enforcement?

- Disable the content filter to collect unrestricted results
- Remove Prompt Shields to reduce interference with prompts
- Start with moderate thresholds and use annotation before blocking
- Increase all harm category thresholds to maximum blocking

### 5. After the guardrails are active, the administrator wants to confirm that they continue working as intended and remain aligned with organizational policy. Which action supports continuous assurance?

- Rely solely on Defender for Cloud recommendations
- Disable existing guardrails during compliance reviews
- Review logs and detections in the Guardrails + controls workspace
- Delete and recreate all filters each month
