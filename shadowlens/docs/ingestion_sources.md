# Where transcripts could come from next

Issue #61. ShadowLens can now receive transcripts automatically through `POST /api/v1/ingest/transcripts` (see the README, "Ingestion API"). This note compares the real sources a connector could read from and push to that endpoint. Building the connectors is out of scope; this is the input for choosing the first one.

Checked against vendor documentation on 1 December 2026. These APIs change often, so check the linked pages again before building anything.

## Summary

| Source | What it captures | Effort | Privacy impact | Fit |
|---|---|---|---|---|
| ChatGPT Enterprise Compliance API | All conversations in a ChatGPT Enterprise or Edu workspace | Medium | Low added exposure: data the company already controls, read by an admin key | Best first connector where ChatGPT Enterprise is used |
| Claude Enterprise Compliance API | claude.ai chats, files and projects of an Enterprise organisation | Medium | Same as above | Second connector, same design as ChatGPT's |
| Microsoft 365 Copilot interaction export (Graph) | Copilot prompts and responses per user | Medium to high | Same, but very broad: Copilot sits inside mail, documents and Teams | Worth it for Microsoft 365 shops; check the API status first |
| LLM gateway or proxy (for example LiteLLM) | Every request that goes through the company's own gateway | Low to medium | Medium: live capture, only of traffic already routed through the gateway | Good for in-house AI tools; it never sees consumer apps |
| Browser extension | Whatever employees type into AI websites, including unapproved tools | High | High: closest to monitoring individual behaviour | Only with strong safeguards; the hardest to justify legally |

The first three have the same shape: a scheduled job reads new conversations from a vendor API with an admin credential, maps each one to the ingestion payload (`messages`, the employee's email, `source`, the vendor's conversation id as `external_id`), and sends it. Because of `external_id`, the job can safely re-read an overlapping time window after a failure.

## 1. ChatGPT Enterprise: Compliance API

- **What it is:** OpenAI's compliance API for ChatGPT Enterprise and Edu workspaces. Its records include conversations, uploaded files, workspace GPT configuration, memories and workspace users. Messages from locked chats are included. It is now part of OpenAI's Compliance Logs Platform, which exports time-windowed JSONL logs. ([OpenAI help: Compliance API](https://help.openai.com/en/articles/9261474), [announcement](https://openai.com/index/new-tools-for-chatgpt-enterprise))
- **Access:** an admin key with log permissions. Enterprise and Edu workspaces only.
- **Effort:**
  - Medium. Page through new conversation logs on a schedule and map each conversation to `messages`.
  - Use the owner's email as `employee_email` and the conversation id as `external_id`.
  - OpenAI documents a newer conversation-log system replacing older stateful routes, so build on the current endpoints.
  - A third-party connector describes a 30-day window for reading logs, so a job that stops for long can miss data. Confirm this in OpenAI's own reference.
- **Pros:**
  - Complete, the company's own data, no software on employees' machines.
  - Closest to ShadowLens's existing ChatGPT format.
- **Cons:**
  - Enterprise and Edu plans only.
  - It covers ChatGPT only.
  - The admin key gives access to the whole workspace, so it must be stored like a secret, with read-only permissions.

## 2. Claude Enterprise: Compliance API

- **What it is:**
  - Anthropic's Compliance API for Claude Enterprise organisations.
  - The flow: list chats to page through their metadata, then fetch one chat's messages.
  - Soft-deleted chats stay visible with `deleted_at` set; hard-deleted ones are gone.
  - It is enabled by the organisation's Primary Owner. Reading chat content needs a Compliance Access Key with the `read:compliance_user_data` scope.
  - Console-only organisations get only an activity feed, no chat content.
  - ([Compliance API docs](https://platform.claude.com/docs/en/manage-claude/compliance-api), [chats, files and projects](https://platform.claude.com/docs/en/manage-claude/compliance-content-data), [support: access the Compliance API](https://support.claude.com/en/articles/13015708-access-the-compliance-api))
- **Effort:**
  - Medium. Same job as for ChatGPT with a different mapping.
  - Skip chats with `deleted_at`, so a chat the employee deleted is not analysed (see privacy below).
- **Pros:**
  - Read-only scope available.
  - A clear list-then-fetch flow that suits incremental syncs.
- **Cons:**
  - Enterprise plans only.
  - It covers claude.ai only, not other tools.

## 3. Microsoft 365 Copilot: interaction export (Microsoft Graph)

- **What it is:** `GET /copilot/users/{id}/interactionHistory/getAllEnterpriseInteractions` returns a user's Microsoft 365 Copilot interactions, including prompts and responses. Change notifications can announce new interactions instead of polling. ([Graph reference](https://learn.microsoft.com/en-us/graph/api/aiinteractionhistory-getallenterpriseinteractions), [resource](https://learn.microsoft.com/en-us/graph/api/resources/aiinteractionhistory), [change notifications](https://learn.microsoft.com/en-ca/microsoft-365/copilot/extensibility/api/ai-services/change-notifications/aiinteraction-changenotifications))
- **Access:**
  - An Entra ID app with `AiEnterpriseInteraction.Read.All`, and users with a Microsoft 365 Copilot licence.
  - A [Microsoft Q&A thread](https://learn.microsoft.com/en-us/answers/questions/5815330/403-forbidden-when-calling-microsoft-graph-copilot) reports 403 errors with application permissions, and some filters were reported as rejected. Prototype before committing to it.
- **Effort:**
  - Medium to high. The query is per user, so the job must page over users.
  - Interactions must be grouped into conversations.
  - Check whether the endpoint you need is in v1.0 or still beta; beta is not supported in production.
- **Pros:**
  - Covers Copilot in Word, Outlook, Teams and the rest of Microsoft 365, where a lot of company AI use happens.
- **Cons:**
  - The broadest data of all: prompts quote mail and documents, so it carries the most personal and confidential data.
  - Licensing and permission setup is heavy.

## 4. An LLM gateway or proxy (for example LiteLLM)

- **What it is:**
  - Companies that build their own AI tools often route model calls through a gateway.
  - LiteLLM's proxy can log input, output and errors to many destinations, or to custom callbacks, configured in its `config.yaml` (`litellm_settings.callbacks`).
  - A callback could send each finished conversation to ShadowLens, or a generic HTTP logger could post to a small adapter that builds the ingestion payload.
  - ([LiteLLM proxy logging](https://docs.litellm.ai/docs/proxy/logging), [custom callbacks](https://docs.litellm.ai/docs/observability/custom_callback), [generic API logger](https://docs.litellm.ai/docs/observability/generic_api))
- **Effort:**
  - Low to medium: one callback plus a mapping.
  - The hard part is grouping single API calls into conversations and knowing which employee made them. The gateway sees a virtual key or a user field, not always an email.
- **Pros:**
  - Near real time.
  - Vendor-neutral: any model behind the gateway.
  - No dependency on enterprise plans.
- **Cons:**
  - It sees only traffic routed through the gateway: in-house tools, not employees using ChatGPT or Claude directly.
  - It adds a component on a critical path, so a slow callback must never slow down the tool itself.

## 5. A browser extension

- **What it is:** a company-managed extension, force-installed through browser policy, that reads conversations on AI websites and sends them to ShadowLens.
- **Effort:**
  - High. One scraper per website, broken by every redesign of those sites.
  - Plus its own authentication, a queue for offline use, and distribution through browser management.
- **Pros:**
  - The only option that sees unapproved tools ("shadow AI").
  - That is the problem the product is named after.
- **Cons:**
  - The most intrusive.
  - Fragile.
  - The hardest to justify under the proportionality rules in `docs/legal_consent.md` (section 5.3 and section 6).
  - Easy to bypass on another browser or device.

## Privacy and consent, for every source

The basis is `docs/legal_consent.md`: legitimate interest (section 4.2), prior information of employees and the works council (section 5), and proportionality (sections 5.3 and 6). Automatic collection does not change the legal basis, but it raises the stakes:

- **Scope it down.**
  - Collect only from the tools and users named in the employee notice.
  - Skip conversations a user deleted.
  - Never back-fill history from before employees were informed.
- **Least privilege.**
  - Read-only vendor credentials, stored as secrets.
  - A ShadowLens API key with only `transcripts:write` (#60).
- **Same safeguards as uploads.**
  - Ingested transcripts are purged like uploads (`docs/legal_consent.md`, section 6). The period is the matched employee's retention preset, or the system default when no member matched. Per-organisation retention is #58.
  - A deleted or purged transcript comes back if a connector resends it. So connectors must not re-read conversations older than the retention period, or an erasure could be undone.
  - Managers see findings, not conversation text.
  - Admins review before any action (section 4.4).
- **Data transfers.** A connector moves conversation text from one processor to another. Record it in the DPIA (section 8.1), and keep the connector in the same region as ShadowLens.
- **Employee matching.** ShadowLens links a transcript only to a member of the receiving organisation, and does not store an email it cannot match (#61).

## Recommendation

1. Start with the **ChatGPT Enterprise** or **Claude Enterprise** compliance API, whichever the pilot company uses: complete data, read-only access, and no software on employees' machines.
2. Add the **gateway** callback for companies with in-house AI tools.
3. Treat **Microsoft 365 Copilot** as a separate project once the API's permissions are confirmed.
4. Keep the **browser extension** for last, and only with a DPIA and works-council agreement specific to it.
