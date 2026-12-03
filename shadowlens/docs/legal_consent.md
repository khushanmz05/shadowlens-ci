# Legal and Consent Basis for Reviewing Employee AI Transcripts

> Issue #19 · Epic 5 — Governance & Ethics · Written 2026-11-11
>
> This is a project write-up, not legal advice. It summarises the rules that
> apply when an employer in the EU (France in particular) uses ShadowLens, and
> turns them into concrete requirements for the product. A real deployment
> needs review by the organisation's Data Protection Officer (DPO) or a lawyer.

## 1. Summary

- Reviewing employees' AI conversations is **processing of personal data** and
  a form of **workplace monitoring**. It is allowed, but only under strict
  conditions: a legitimate purpose, proportionality, prior information, and
  safeguards.
- **Consent is not the right legal basis.** Employees can't freely refuse their
  employer. The basis is the employer's **legitimate interest** (GDPR
  Art. 6(1)(f)), backed by a documented balancing test.
- A **Data Protection Impact Assessment (DPIA)** is required before use,
  because this is systematic monitoring of employees.
- Employees (and in France the works council, *CSE*) must be **informed before**
  the tool is used. Secret monitoring is unlawful, and evidence from it can't be
  used against an employee.
- ShadowLens flags conversations. **A human must make every decision**. No
  disciplinary action may follow automatically from a classifier output.
- Under the EU AI Act, AI that monitors and evaluates workers' behaviour is
  **high-risk** (Annex III, point 4). Those obligations apply from
  **2 December 2027**.
- **Product consequences:** access control (#18, #59), data retention (#17,
  #58), minimal raw-content access, access logging, transparency notices and
  care with third-party AI providers. See [section 9](#9-requirements-for-shadowlens).

## 2. What ShadowLens processes

| Data | Source | Personal data? |
|---|---|---|
| Full conversation text between an employee and an AI assistant | Upload / future ingestion API (#61) | Yes, and may contain **special-category data** (health, union membership, religion, etc.) or third parties' data that the employee pasted in |
| Uploader, employee and organisation links (`user_id`, `organisation_id`) | Upload context | Yes |
| Classifier results: privacy-leak flag and probability, illegal-request category, usage-quality label | Jev / LLM judge via OpenRouter | Yes. This is an **evaluation of a person's behaviour** |
| Usage metrics (length, human/AI share, tool calls) | Computed | Yes, once linked to a person |
| Upload time and filename | Upload | Yes, once linked to a person |

Two points shape everything below:

1. **The content is unpredictable.** People paste anything into AI assistants,
   including customer data, medical questions and personal problems. ShadowLens
   must assume every transcript may contain sensitive data.
2. **The output judges people.** "Privacy leak", "illegal request" and "poor
   usage quality" are assessments of an employee's conduct. That is what makes
   this monitoring rather than simple IT logging.

## 3. Roles

| Party | GDPR role |
|---|---|
| Employer (the organisation using ShadowLens) | **Controller.** Decides why and how employees' transcripts are reviewed and carries the obligations below |
| ShadowLens operator, when offered as a hosted service | **Processor** (Art. 28): needs a data processing agreement with each organisation |
| OpenRouter and the model providers behind it (Jev, OpenAI for the LLM judge) | **Sub-processors.** Transcript text is sent to them for classification |

In the current local setup each organisation runs its own instance and is the
only controller. The multi-organisation platform (#47) would make the
operator a processor.

## 4. Legal basis

### 4.1 Why not consent

GDPR consent must be freely given (Art. 4(11), Art. 7). In employment, the
imbalance of power means an employee can rarely refuse without fearing
consequences. The European Data Protection Board (EDPB Guidelines 05/2020 on
consent) and the former Article 29 Working Party (Opinion 2/2017 on data
processing at work) both say consent is generally **not valid** for monitoring
by the employer. Building ShadowLens on "the employee clicked accept" would make
the whole processing unlawful the moment that consent is challenged.

### 4.2 Legitimate interest (Art. 6(1)(f))

The appropriate basis is the employer's legitimate interest. It requires a
three-part test, which the organisation must document:

1. **Legitimate purpose.** For ShadowLens this can be:
   - preventing leaks of confidential company or customer data into external
     AI services
   - detecting use of AI tools for unlawful or policy-violating purposes
   - understanding how well AI tools are used, in order to train staff
   - the employer's own GDPR duty to secure personal data it is responsible for
     (Art. 32), since employees pasting customer data into AI tools is itself a
     data breach risk

   Purposes that are **not acceptable**: general productivity surveillance,
   profiling individuals' private lives, or collecting evidence "just in case".
2. **Necessity.** Is reviewing transcripts necessary, or would something less
   intrusive work, such as blocking tools, DLP rules, training or aggregated
   statistics only? The organisation must explain why less intrusive means are
   not enough.
3. **Balancing.** The employee's privacy must not override the employer's
   interest. This depends on the safeguards in [section 6](#6-proportionality-and-safeguards):
   scope (company tools and accounts only), minimal access to raw content,
   short retention, transparency, and human review.

### 4.3 Special-category data (Art. 9)

ShadowLens does not set out to collect health, religious or similar data, but
transcripts may contain it. The organisation can't rely on legitimate interest
for such data. In practice this means **minimising contact with it**:

- no classifier targets special categories
- raw content is visible only to a few authorised reviewers (#59)
- the content is deleted quickly (#17)
- reviewers are instructed not to use incidental sensitive information

### 4.4 Automated decisions (Art. 22)

Employees have the right not to be subject to a decision **based solely** on
automated processing that significantly affects them. ShadowLens must therefore:

- present classifier outputs as **predictions to review**, not verdicts (the
  current UI already labels findings as "Predictions are not verified
  incidents" and has a `needs_review` tier, see `docs/confidence_threshold.md`)
- never trigger sanctions, alerts to HR or ratings of individuals without a
  human reviewing the evidence first
- record that a human reviewed an incident before any action (future
  incident-review workflow)

## 5. Transparency and prior information

### 5.1 Employees (GDPR Art. 12–14; French Labour Code L1222-4)

Before any transcript is collected, employees must receive clear information
covering:

- that their conversations with AI assistants on company tools or accounts may
  be collected and analysed by ShadowLens
- the purposes (see 4.2) and the legal basis (legitimate interest, with the
  right to see the balancing assessment)
- what is analysed (privacy leaks, illegal or policy-violating requests, usage
  quality) and that it is done by AI with human review
- who can see findings and who can see raw content
- retention periods
- the third-party AI providers involved and any transfers outside the EU
- their rights (section 7) and the DPO contact

In France, information collected about an employee by a system they were **not
told about beforehand** can't be used against them (L1222-4). Covert monitoring
also undermines the evidence in any dispute.

### 5.2 Works council (France: CSE, L2312-38)

In companies with a CSE, the employer must **inform and consult** it before
introducing tools that allow monitoring of employees' activity. For high-risk
AI, the EU AI Act separately requires deployers to inform workers'
representatives and the affected workers before putting the system into
service (Art. 26(7)).

### 5.3 Proportionality in labour law (French Labour Code L1121-1)

Restrictions on employees' rights and freedoms must be justified by the nature
of the task and proportionate to the aim. This supports the same limits as the
GDPR balancing test.

## 6. Proportionality and safeguards

| Safeguard | Why | How ShadowLens supports it |
|---|---|---|
| **Scope limited to work tools** | Personal AI accounts and private use are outside a legitimate monitoring purpose | Collect only from company-managed accounts and integrations (#61); document the scope in the notice |
| **Findings before content** | Most purposes only need to know *that* something happened | Default views show findings and aggregates; raw text needs a specific permission (#59) |
| **Few people can read raw content** | Raw conversations are the most intrusive data | `transcripts.read_content` permission granted to named reviewers only (#59) |
| **Access logging** | Accountability; lets employees and the DPO check who looked | Log every view of raw transcript content (#59) |
| **Aggregation for managers** | Managers need trends, not individuals' conversations | Managers see team-level trends and findings, scoped to their team (#56, #59) |
| **Short retention** | Storage limitation (Art. 5(1)(e)) | Retention policy and purge job (#17), per organisation (#58) |
| **Human review** | Art. 22; classifier errors (see `docs/evaluation_report.md`) | `needs_review` tier; incidents are predictions until a human confirms |
| **Organisation isolation** | One company must never see another's data | Tenant isolation (#18, #55) |
| **Security** | Art. 32 | Authentication (#54), backend-enforced permissions, HTTPS in production, encrypted backups |
| **Care with AI providers** | Content leaves the organisation | See 6.1 |

### 6.1 Third-party AI providers

Every transcript is sent to OpenRouter and on to the classifier models: in
parts of up to `SHADOWLENS_CLASSIFY_CHUNK_CHARS` characters (default 6,000),
at most `SHADOWLENS_MAX_CLASSIFY_CHUNKS` parts (default 10), so up to about
60,000 characters of each conversation by default (#53). Raising either
setting sends more of each conversation. The organisation must:

- sign or accept data processing terms with OpenRouter and check the model
  providers' terms (sub-processors)
- configure OpenRouter so that requests go **only to providers that do not
  train on or retain prompts** (OpenRouter's privacy and data-policy settings)
- cover **transfers outside the EU**: the providers are US-based, so the
  transfer relies on the EU–US Data Privacy Framework or standard contractual
  clauses
- list the providers in the employee notice

Removing personal data from transcripts before sending them would defeat
privacy-leak detection, which looks for exactly that data. What *can* be
minimised is the **employee's identity**: only the conversation text is sent to
the classifiers, never the employee's name, email or organisation.

## 7. Employees' rights

| Right | What it means here |
|---|---|
| Access (Art. 15) | An employee can obtain their transcripts, the findings about them and who accessed them. A future admin export per employee would make this practical |
| Rectification (Art. 16) | An employee can contest a finding. The review record must keep their explanation alongside it |
| Erasure (Art. 17) | Applies once data is no longer needed or the processing was unlawful. Retention purges handle the normal case; manual deletion covers the rest |
| Objection (Art. 21) | Because the basis is legitimate interest, employees may object. The employer must stop unless it shows compelling grounds, which should be assessed case by case |
| Not to be subject to automated decisions (Art. 22) | See 4.4 |
| Complaint | To the national authority (CNIL in France) |

## 8. DPIA and EU AI Act

### 8.1 DPIA (GDPR Art. 35)

A DPIA is mandatory before deployment. ShadowLens meets several of the
criteria that make a DPIA required: systematic monitoring, evaluation of people,
vulnerable data subjects (employees, because of the power imbalance),
possibly sensitive data, and use of new technology (AI classifiers). CNIL's
list of processing that always requires a DPIA explicitly includes processing
used for **systematic monitoring of employees' activity**.

The DPIA should reuse this document (purpose, necessity, balancing), the
evaluation results (error rates and what false positives mean for employees),
and the safeguards in section 6.

### 8.2 EU AI Act

- AI systems used to **monitor and evaluate the performance and behaviour** of
  people in work relationships are **high-risk** (Annex III, point 4(b)).
  ShadowLens's classification of individual employees' conversations falls in
  this category.
- After the Digital Omnibus amendment (Regulation (EU) 2026/1744), the
  high-risk obligations for Annex III systems apply from **2 December 2027**
  (originally 2 August 2026).
- Obligations for a **deployer** (the employer) then include:
  - using the system according to its instructions
  - human oversight by trained, competent people
  - monitoring its operation and keeping its logs
  - informing workers and their representatives before use (Art. 26)
- As the **provider**, ShadowLens's operator would need risk management,
  documentation of training/evaluation data and accuracy, logging, transparency
  and human-oversight features before that date.
- **Already prohibited** (since February 2025): emotion recognition in the
  workplace (Art. 5(1)(f)). ShadowLens must not add features that infer
  employees' emotions or mood from their conversations.

## 9. Requirements for ShadowLens

| # | Requirement | Where |
|---|---|---|
| R1 | Every endpoint requires authentication; access is enforced in the backend | #54, #18 |
| R2 | Organisations are fully isolated from each other | #18, #55 |
| R3 | Raw transcript content needs a dedicated permission; managers see findings and team aggregates by default | #59, #56 |
| R4 | Every view of raw content is logged (who, which transcript, when) | #59 |
| R5 | Raw content deleted after a retention preset of **1 week, 1 month or 1 year**, set per user (default **1 month**); findings and metrics without content kept **12 months**. Configurable per organisation later. Keeping transcripts linked to an open incident longer needs an incident-review workflow first | #17, #58 |
| R6 | Findings are labelled as predictions; no automatic action against an employee; human review recorded before action | Existing UI wording, future review workflow |
| R7 | Only conversation text is sent to classifiers, never the employee's identity; OpenRouter set to providers that don't retain or train on data | #53, deployment docs |
| R8 | No emotion or mood inference features | Product rule |
| R9 | An in-app "GDPR & privacy" page (the sidebar placeholder) explains to users what is processed, why and for how long, and links to the organisation's employee notice | Follow-up issue |
| R10 | Admins can export all data about one employee (access requests) and delete it (erasure) | Follow-up issue |
| R11 | Collection covers company-managed accounts and tools only | #61 |

The retention values in R5 were decided in #17. A one-month default leaves
time to review and act on an incident while keeping the most intrusive data
for the shortest time. Aggregated findings stay useful for trends (#12) over a
year.

### Organisation checklist before deployment

- [ ] Purposes defined and documented; legitimate-interest balancing test written
- [ ] DPIA completed and validated by the DPO
- [ ] CSE informed and consulted (France)
- [ ] Employee notice published before collection starts
- [ ] Data processing terms with ShadowLens (if hosted), OpenRouter and model providers; transfer mechanism checked
- [ ] Reviewers named, trained, and bound by confidentiality
- [ ] Retention periods configured
- [ ] Record of processing activities (Art. 30) updated

## 10. References

- GDPR: Regulation (EU) 2016/679, Art. 4(11), 5, 6(1)(f), 7, 9, 12–17, 21, 22, 28, 30, 32, 35, 44–49, 88
- EDPB Guidelines 05/2020 on consent; Article 29 Working Party Opinion 2/2017 on data processing at work
- EU AI Act: Regulation (EU) 2024/1689, Art. 5(1)(f), Art. 26, Annex III point 4; amended by Regulation (EU) 2026/1744 (Digital Omnibus)
- French Labour Code: L1121-1 (proportionality), L1222-4 (prior information), L2312-38 (CSE consultation)
- CNIL: guidance on workplace monitoring and the list of processing operations requiring a DPIA
