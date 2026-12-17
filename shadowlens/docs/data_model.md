# ShadowLens Data Model

## 1. Purpose

This document defines the data model for transcripts, parsed entries, users, organisations, and organisation-specific administrative roles. It establishes the relationships required for future authentication, access control, dashboard features, and transcript metrics.

The schema is designed to extend the existing SQLite database while preserving previously stored transcript records.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    ORGANISATION ||--o{ ORGANISATION_MEMBERSHIP : has
    USER ||--o{ ORGANISATION_MEMBERSHIP : joins
    ORGANISATION o|--o{ TRANSCRIPT : contains
    USER o|--o{ TRANSCRIPT : uploads
    TRANSCRIPT ||--o{ PARSED_ENTRY : contains

    ORGANISATION {
        int id PK
        string name
        string created_at
    }

    USER {
        int id PK
        string email UK
        string display_name
        string created_at
    }

    ORGANISATION_MEMBERSHIP {
        int user_id PK, FK
        int organisation_id PK, FK
        string role
    }

    TRANSCRIPT {
        int id PK
        string filename
        string content
        string uploaded_at
        int organisation_id FK
        int uploaded_by_user_id FK
        int privacy_leak_flag
        float privacy_leak_prob
        string illegal_request_category
        float illegal_request_prob
        string usage_quality_label
        string classifier_used
        string raw_result
    }

    PARSED_ENTRY {
        int id PK
        int transcript_id FK
        int sequence_number
        string role
        string content
    }
```

## 3. Entities and Attributes

### Organisation

Represents a tenant or group that owns and manages transcripts.

| Attribute | Purpose |
|---|---|
| `id` | Primary key |
| `name` | Organisation name |
| `created_at` | Creation timestamp |
| `retention_days` | Days its conversation text is kept; `NULL` means the system default (#58, see `docs/retention.md`) |

### User

Represents a person who may belong to one or more organisations.

| Attribute | Purpose |
|---|---|
| `id` | Primary key |
| `email` | Unique user email |
| `display_name` | Optional display name |
| `created_at` | Creation timestamp |

Authentication credentials and login flows are outside this issue's scope.

### Organisation membership

Connects a user to an organisation and assigns a role within that organisation.

| Attribute | Purpose |
|---|---|
| `user_id` | Foreign key to `users.id` |
| `organisation_id` | Foreign key to `organisations.id` |
| `role` | Membership role, such as `admin` or `manager` |

The composite primary key (`user_id`, `organisation_id`) prevents duplicate memberships for the same user and organisation.

The capabilities of each role are defined in issue #18 and enforced in `backend/app/access.py` (see the README, "Organisations and roles").

### Transcript

Represents an uploaded conversation and its existing classification results.

The existing attributes are retained: `id`, `filename`, `content`, `uploaded_at`, `privacy_leak_flag`, `privacy_leak_prob`, `illegal_request_category`, `illegal_request_prob`, `usage_quality_label`, `classifier_used`, and `raw_result`.

Two nullable foreign keys are added:

- `organisation_id`: the organisation associated with the transcript.
- `uploaded_by_user_id`: the user who uploaded it.

Both fields remain nullable to preserve existing records and support the current upload flow before authentication is implemented.

Later additions:
- `uploaded_by_api_key_id`: the API key a transcript was sent with (#60).
- `external_id` and `source`: the sender's id, unique per organisation, and where the transcript came from (#61).
- `content_purged_at`: when retention removed the conversation text (#17).
- `team_id`: the uploader's team at upload (#56), or `NULL`. Set to `NULL` when the team is deleted.
- `classified_chars`, `total_chars`, `classify_calls`: how much of the text the classifiers read, its length, and the calls it took (#53). Kept when the text is purged. Transcripts stored before #53 whose text was still there were given `min(length, 6000)`, their length and 1 on upgrade; `NULL` means unknown.
- `classifier_version`: the classifier version the transcript was classified with (#92), a foreign key to `classifier_versions.id`; `legacy` for transcripts classified before versions existed. `classifier_versions` (`id`, `name`, `config`, `first_used_at`) holds each version's full configuration; see `docs/classifier_versions.md`.

### Team

A group of members inside an organisation, such as Sales (#56). Deleted with its organisation.

| Attribute | Purpose |
|---|---|
| `id` | Primary key |
| `organisation_id` | Foreign key to `organisations.id` |
| `name` | 1 to 60 characters, unique per organisation ignoring case |
| `created_at` | Creation timestamp |
| `retention_days` | The team's own retention period in days; `NULL` means none. It only applies when shorter than the period its transcripts get otherwise (#89) |

### Team membership

A member's team in one organisation; at most one per member (`team_memberships`, primary key `user_id`, `organisation_id`). It references the organisation membership, so it goes when the member leaves, and the team, so it goes when the team is deleted. No row means "No team".

`team_first_assignments` (`user_id`, `organisation_id`) records that a member has had a team in the organisation, so only their first team takes their earlier transcripts. `transcripts.team_id` and `team_memberships.team_id` are indexed.

### Retention change

Records each change to an organisation's retention period (#58) or one of its teams' (#89: `team_name` is the team's name at the time, `NULL` for the organisation's own). Rows are deleted with the organisation; the author becomes `NULL` if their account is deleted.

| Attribute | Purpose |
|---|---|
| `id` | Primary key |
| `organisation_id` | Foreign key to `organisations.id` |
| `changed_by_user_id` | Foreign key to `users.id`, nullable |
| `changed_at` | When it changed |
| `old_days`, `new_days` | The period before and after; `NULL` is the system default |

### Member permission

A manager's switch away from the default permissions (#59, `member_permissions`, primary key `user_id`, `organisation_id`, `permission`). `granted` is 1 or 0. Only differences from the defaults are stored. It references the organisation membership, so it goes when the member leaves; it is kept across role changes. The permissions are listed in `docs/permissions.md`.

### Permission change

Records each switch (#59, `permission_changes`): `organisation_id` (deleted with the organisation), `member_user_id` and `changed_by_user_id` (`NULL` once the account is deleted), `member_name` as it was, `changed_at`, `permission`, `granted`.

### Content view

The conversation access log (#59, `content_views`): who was shown a transcript's conversation text, and when. `organisation_id` (deleted with the organisation), `transcript_id` and `user_id` (`NULL` once deleted), `filename` and `user_name` as they were, `viewed_at`. Indexed by organisation and time, and by transcript.

### Parsed entry

Represents one individual message extracted from a transcript.

| Attribute | Purpose |
|---|---|
| `id` | Primary key |
| `transcript_id` | Foreign key to the parent transcript |
| `sequence_number` | Message order within the transcript |
| `role` | Speaker, such as `User` or `AI` |
| `content` | Message text |

The unique constraint on (`transcript_id`, `sequence_number`) prevents duplicate sequence positions within one transcript.

## 4. Relationships and Cardinalities

1. **Organisation to membership — one-to-many:** an organisation can have multiple memberships; each membership belongs to exactly one organisation.
2. **User to membership — one-to-many:** a user can have memberships in multiple organisations; each membership belongs to exactly one user. Together, these relationships form a many-to-many relationship between users and organisations.
3. **Organisation to transcript — one-to-many:** an organisation can contain many transcripts. A transcript belongs to at most one organisation; its organisation may be unset.
4. **User to transcript — one-to-many:** a user can upload multiple transcripts. A transcript records at most one uploader; the uploader may be unset.
5. **Transcript to parsed entry — one-to-many:** a transcript can contain zero or more parsed entries. Each parsed entry belongs to exactly one transcript.

## 5. Role and Access-Control Design

Roles are stored on the organisation membership, rather than globally on the user. This allows a user to have different roles in different organisations.

The role values are `admin` and `manager`, enforced by a SQLite `CHECK` constraint. Admins have every permission; a manager has the defaults plus their switches in `member_permissions` (#59, see `docs/permissions.md`).

This schema supports future checks such as whether a user belongs to the organisation associated with a transcript and what role they have there. It does not itself authenticate users or enforce API permissions.

## 6. Required SQLite Schema Changes

The migration extends the existing schema as follows:

- Create `organisations`.
- Create `users`, with a unique email.
- Create `organisation_memberships`, with foreign keys, a composite primary key, and a role constraint.
- Add nullable `organisation_id` and `uploaded_by_user_id` columns to `transcripts` if they do not already exist.
- Create `parsed_entries`, with a foreign key to `transcripts`, ordered sequence numbers, and a uniqueness constraint.

SQLite foreign-key enforcement must be enabled on every connection that performs database operations.

## 7. Migration and Existing Data

The current application stores transcript classification results in an existing SQLite database. The migration must preserve these records rather than dropping or rebuilding the `transcripts` table.

The migration approach is additive and idempotent:

1. Create the new tables if they do not exist.
2. Inspect the existing `transcripts` columns.
3. Add each new ownership column only if it is missing.
4. Preserve all existing transcript IDs, content, timestamps, and classification results.
5. Leave ownership fields `NULL` for historical records because their organisation and uploader may be unknown.
6. Commit schema changes safely and roll back on failure where supported.
7. Verify the schema, foreign-key integrity, and the continued presence of existing transcripts.

There is no existing dedicated migration framework. The initial implementation uses application-managed schema initialization. A separate migration framework is not introduced by this issue.

## 8. Related Work and Scope

- **Issue #18 — Access control: admin vs. manager roles:** confirm the intended role permissions before enforcement.
- **Issue #10 — Frontend authentication and dashboard:** use this model to support future authentication and organisation-aware UI requirements.
- **Transcript metrics:** preserve the existing transcript classification fields and ensure metrics can continue to read existing records.

This issue defines and stores the relationships. Authentication, permission enforcement, frontend changes, and changes to metric definitions remain outside its scope.
