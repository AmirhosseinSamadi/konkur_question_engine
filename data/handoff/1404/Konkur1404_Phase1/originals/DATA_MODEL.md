# Data model (public schema)

Enums: `app_role(student,admin)`, `publication_status(draft,published,archived)`, `access_level(free,premium)`, `answer_key_status(official,independent,conflict,unresolved)`, `exam_field(cs,ce,it)`, `exam_level(msc,phd)`, `subscription_status`, `entitlement_source(subscription,admin_grant)`.

| Table | Purpose / key columns |
|---|---|
| `profiles` | 1:1 with `auth.users`; `role`, `display_name`. Created by trigger. |
| `courses` | `slug` (dsa, logic, stat), `title`, `sort_order`, `status` |
| `chapters` | `course_id`, `slug` (c1…), `access_level` (default free), unique (course, slug) |
| `lessons` | one per chapter (`chapter_id` unique); `content` HTML with MathJax delimiters; `import_hash`, `manually_edited` |
| `exam_sources` | unique (field, level, year); `source_ref` optional documentation pointer, never read at runtime |
| `questions` | `legacy_id` unique (e.g. `cs-msc-1405-71`), course/chapter/source FKs, `original_question_number`, `statement`, `code`, `correct_options smallint[]` (multi-answer), `explanation`, `notes`, `key_status`, `legacy_nokey`, `needs_review`, `status`, `import_hash`, `manually_edited` |
| `question_options` | PK (question_id, position) |
| `question_progress` | PK (user_id, question_id): `last_pick`, `is_correct`, `attempt_count`, `bookmarked`, `review_later` (legacy `rev`), `last_activity_at` |
| `lesson_progress` | PK (user_id, lesson_id): `completed`, `last_read_at` |
| `exam_attempts` | mock exam: `question_ids uuid[]`, `duration_seconds`, `finished_at`, `correct/wrong/blank_count`, `percent` (owner-only RLS) |
| `exam_attempt_answers` | PK (attempt_id, question_id), `pick` |
| `plans`, `subscriptions`, `entitlements` | billing-agnostic access model |

Functions: `record_answer(question, pick)` (grades in DB, upserts progress, bumps attempts), `set_question_flag(question, flag, value)`, `finish_exam(attempt, answers jsonb)` (scoring (3*correct - wrong) / (3*total), idempotent), all security invoker; `is_admin()`, `can_access_chapter(uuid)`, `set_updated_at()`, `handle_new_user()`.

## Key-status rule
Default: legacy `nokey:true` -> `independent`, otherwise `official`. `content/legacy/key-status-overrides.json` lists 10 ids whose own legacy note says otherwise (6 `conflict`, 4 `independent`) with the note as reason; they get `needs_review = true`. `unresolved` is in the enum but no migrated question uses it yet. Nothing else was inferred.

## Mapping of legacy browser state (not migrated, no server data)
`STATE[id] = {pick, st, open, rev}` in `localStorage` -> `question_progress(last_pick, is_correct, review_later)`. `open` is UI-only and dropped. A client-side import of saved progress is a later feature (keyed by `legacy_id`).

## Notes (migration 7)
`user_notes(id, user_id, chapter_id, anchor 's<n>' or null, body <= 8000 chars, image_paths text[] <= 6)`. Owner-only RLS; insert/update also require chapter access. Images are Storage objects in private bucket `note-images` named `<user_id>/<uuid>.<ext>`; Storage policies allow select/insert/delete only inside the caller's own folder. The anchor is the position of the lesson `h2` (`s1` = first), so reordering headings in a lesson would shift existing notes.
