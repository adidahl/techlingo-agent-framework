# Ground AI using trusted data

Generative AI can produce convincing but incorrect information. For businesses, inaccurate outputs can lead to poor decisions, compliance risks, and loss of trust. Two key strategies help address this challenge: **grounding** and **retrieval-augmented generation (RAG)**. These approaches help ensure AI responses are based on verified, relevant data, making them more accurate and trustworthy.
## What is grounding?
![](./images/03-grounding-36a7de0ea735.png)
Grounding means connecting AI responses to authoritative data sources. Instead of relying solely on the model’s training data, grounded AI uses real-time or enterprise-specific information to produce answers.
Note
**Example** : grounded versus ungrounded responses
  * **Ungrounded response** : "The latest compliance regulation for your industry is ISO 27001:2013." This information might be outdated or incorrect.
  * **Grounded response** : "According to your company’s compliance portal, the latest regulation update is ISO 27001:2022." This information is verified from your internal source.


**Grounding is critical for** :
  * **Accuracy** : By reducing convincing but incorrect information and misinformation.
  * **Compliance** : By ensuring outputs align with regulatory requirements.
  * **Trust** : By building confidence among employees and customers.


The following table outlines some of the business risks without grounding:
Expand table  
| Risk  | Impact on Business  |  
| --- | --- |  
| Incorrect answers  | Poor decisions, operational inefficiency  |  
| Compliance failure  | Legal penalties, reputational damage  |  
| Loss of trust  | Reduced adoption of AI tools  |  
Microsoft Copilot and similar AI assistants rely on grounding to deliver reliable answers. For example:
  * When drafting a report, Copilot can pull data from your organization’s SharePoint or Teams files.
  * When answering compliance questions, it can reference your internal policy documents.


This orchestration ensures responses aren't just plausible—they’re accurate and relevant to your business context.
## What is retrieval-augmented generation (RAG)?
RAG is a technique that you can use to ground a language model. In other words, it's a process for retrieving information that's relevant to the user's initial prompt. In general terms, the RAG pattern incorporates the following steps:
![Diagram of the retrieval augmented generation pattern.](./images/03-rag-pattern-522083f1fb85.png)
  1. Retrieve grounding data based on the initial user-entered prompt.
  2. Augment the prompt with grounding data.
  3. Use a language model to generate a grounded response.


By retrieving context from a specified data source, you ensure that the language model uses relevant information when responding, instead of relying on its training data.
Using RAG is a powerful and easy-to-use technique for many cases in which you want to ground your language model and improve the factual accuracy of your generative AI app's responses.
Tip
A simple analogy is to think of RAG as asking an expert to check the latest manual before answering your question.
![](./images/03-expert-bc3ce7aa5a03.png)
Grounding is especially important in:
  * **Regulated industries** : Finance, healthcare, legal services.
  * **Compliance-heavy scenarios** : Policy updates, audit preparation.
  * **Customer-facing applications** : Chatbots, support tools.


Leaders should ensure there is:
  * Access to authoritative data sources.
  * Integration between AI tools and enterprise systems.
  * Governance policies for data accuracy.


Strategic benefits that grounded AI delivers include:
  * **Accuracy** : Decisions based on verified information.
  * **Trust** : Confidence in AI outputs drives adoption.
  * **Regulatory alignment** : Reduces risk of noncompliance.


Grounding and RAG are essential for making generative AI reliable in enterprise settings. By connecting AI to trusted data sources and using retrieval techniques, organizations can reduce risk, improve decision-making, and build trust in AI solutions.
