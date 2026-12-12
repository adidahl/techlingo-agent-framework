# Configure and apply guardrails in Microsoft Foundry

Once you understand how each safety control works, the next step is configuring a **content filter** in **Microsoft Foundry**. Content filters are one of the key guardrail components that analyze prompts and responses for potentially harmful, ungrounded, or policy-violating content.
The **Guardrails + controls** workspace provides a single place to define how content is reviewed and filtered across AI workloads. The process involves creating a configuration, defining input and output filters, linking them to model deployments, and reviewing settings before deployment.
## Step 1: Add basic information
Start by naming your content filter. A clear, descriptive name makes it easy to identify and maintain configurations across projects.
  * Choose names that describe the filter's purpose, like **InternalCopilotFilter** or **CustomerSupportFilter**.
  * Keep naming conventions consistent so configurations can be tracked and updated easily.
[ ![Screenshot showing the Basic information page in Microsoft Foundry with a guardrail name entered.](./images/basic-information-cdf80012fb34.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/basic-information.png#lightbox)


Naming with purpose helps ensure the right protections are applied in the right environments.
## Step 2: Define input filters
Input filters evaluate prompts before they reach the model. These settings form your first layer of defense, helping you control what data and instructions are accepted.
  * **Harm categories** define thresholds for blocking unsafe input across categories like violence, hate, sexual, and self-harm. Higher thresholds block more aggressively, while lower thresholds allow more flexibility.
  * **Prompt Shields** detect jailbreak or indirect prompt-injection attempts. You can choose to annotate only, annotate and block, or turn them off depending on enforcement needs.
  * **Blocklists** restrict sensitive phrases, code names, or internal identifiers. Applying a blocklist here helps reduce the risk of data leakage and enforces internal handling rules.
[ ![Screenshot showing the Input filter page with harm categories, prompt shields, and a selected RestrictedTermsList.](./images/set-input-filter-b4d844eaa1c5.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/set-input-filter.png#lightbox)


Input filters are especially valuable for protecting shared or externally accessible workloads where prompts can vary widely in quality and intent.
## Step 3: Configure output filters
Output filters review model responses before they're delivered to users. They protect against sensitive or inaccurate data being released and help maintain response integrity.
  * **Harm category thresholds** determine what level of generated content is acceptable or blocked.
  * **Protected material detection** identifies proprietary or non-Microsoft content in text or code and can either annotate or block it.
  * **Groundedness detection** (preview) evaluates whether responses are supported by source data to improve reliability and reduce unsupported statements.
[ ![Screenshot showing the Output filter page with harm thresholds, protected material detection, and groundedness options.](./images/set-output-filter-8a7080d3bbe9.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/set-output-filter.png#lightbox)


You can mirror the input settings or adjust thresholds for outbound content. For example, internal workloads might allow more flexibility than customer-facing deployments.
## Step 4: Connect filters to deployments
Once your filters are configured, link them to the model deployments where they apply. This step determines where your protections take effect and ensures consistency across workloads.
  * Connect filters to existing deployments or assign them to new ones during creation.
  * Use shared configurations for similar workloads to maintain predictable safety behavior.
  * Periodically review connections to ensure all active models remain protected.
[ ![Screenshot showing the Connection page with a content filter applied to the Contoso Customer Support model deployment.](./images/apply-filter-deployments-e86f1c75418d.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/apply-filter-deployments.png#lightbox)


Taking the time to review deployment connections helps you avoid gaps where a model might run without the intended guardrails in place.
## Step 5: Review and finalize
Before saving, verify that your configuration aligns with your organization's safety and compliance goals.
  * Review all selected thresholds, Prompt Shield settings, and blocklists.
  * Confirm that both input and output filters reflect your intended protection level.
  * Save the configuration once you're confident it's ready for use.
[ ![Screenshot showing the Review page summarizing input, output, and blocklist settings before creating the guardrail.](./images/review-filter-cbf2b45c09dc.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/review-filter.png#lightbox)


Each content filter you create becomes a reusable policy component that can be duplicated, modified, or extended as organizational requirements evolve.
## Step 6: Validate the configuration
After configuration, validation ensures your filters behave as intended. Use the **Try it out** tab in **Guardrails + controls** to simulate prompts and verify that the system correctly classifies or blocks content.
  * Test both **input** and **output** scenarios to confirm your filters respond appropriately.
  * Record results to identify where thresholds or actions like _annotate only_ vs. _annotate and block_ , might need adjustment.
  * Confirm that detections appear in logs or activity details to verify audit visibility and traceability.
[ ![Screenshot showing the Try it out page in Microsoft Foundry with configured harm category thresholds and a test result marked as allowed.](./images/test-content-filter-ac9e0c37cc36.png) ](https://learn.microsoft.com/en-us/training/wwl-sci/azure-ai-foundry-configure-manage-guardrails/media/test-content-filter.png#lightbox)


Validation helps fine-tune protections, catch configuration gaps, and build assurance that your AI workloads will respond safely under real-world conditions.
Configuring and validating content filters helps ensure prompts and responses remain within defined safety boundaries. These filters provide a consistent protection layer across AI workloads by combining harm detection, Prompt Shields, and blocklists into a single, enforceable control.
