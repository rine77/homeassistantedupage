<p align="center">
  <img src="custom_components/homeassistantedupage/brand/icon@2x.png" alt="EduPage for Home Assistant" width="160">
</p>

<h1 align="center">EduPage for Home Assistant</h1>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Default-orange.svg" alt="HACS"></a>
  <a href="https://github.com/rine77/homeassistantedupage/actions/workflows/hassfest.yml"><img src="https://github.com/rine77/homeassistantedupage/actions/workflows/hassfest.yml/badge.svg" alt="Validate with hassfest"></a>
  <a href="https://github.com/rine77/homeassistantedupage/actions/workflows/tests.yml"><img src="https://github.com/rine77/homeassistantedupage/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://www.buymeacoffee.com/rine77"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black" alt="Support"></a>
</p>

<p align="center">
  <b>English</b> |
  <a href="README.sk.md">Slovenčina</a> |
  <a href="README.pl.md">Polski</a> |
  <a href="README.de.md">Deutsch</a>
</p>

EduPage for Home Assistant is an unofficial custom integration for the [EduPage](https://www.edupage.org/) school information system. It imports school data into Home Assistant so it can be displayed in calendars and dashboards or used in templates, scripts, and automations.

The integration is based on the [edupage-api](https://github.com/EdupageAPI/edupage-api) Python library.

> [!IMPORTANT]
> This project is not affiliated with or supported by EduPage. The information available to Home Assistant depends on the features enabled by the school and the permissions of the EduPage account.

## Supported account types

| Account type | Status |
| --- | --- |
| Student | Supported |
| Parent | Supported |
| Teacher | In development |

Teacher account support is currently being developed and validated
with community testers. See [#162](https://github.com/rine77/homeassistantedupage/issues/162)
and [#170](https://github.com/rine77/homeassistantedupage/pull/170)
for the ongoing pilot.

Feature availability depends on account permissions, school
configuration and EduPage API capabilities.

## Project status and roadmap

The integration is actively maintained and is progressing towards
a stable 1.0 release.

Our current development priorities are:

- Reliability and account handling
- Teacher account support
- Student and parent experience
- Automation-friendly Home Assistant integration
- Quality and maintainability

See [Road to 1.0 – The Next Chapter](https://github.com/rine77/homeassistantedupage/discussions/172)
for our development goals, release criteria and community discussions.

The roadmap describes development priorities rather than a fixed
release schedule.

<details>
<summary>Table of contents</summary>

- [Features](#features)
- [Installation](#installation)
- [Configuration](#configuration)
- [Authentication](#authentication-and-reauthentication)
- [Entities](#entities)
- [Calendars](#calendars)
- [Homework](#homework-to-do-list)
- [Assignment summary sensors](#assignment-summary-sensors)
- [Grades](#grade-sensors)
- [Text assessments](#text-assessments)
- [Notifications](#notifications)
- [Substitution and ringing sensors](#substitution-and-ringing-sensors)
- [Services](#services)
- [Update interval](#update-interval)
- [Troubleshooting](#troubleshooting)
- [Privacy and security](#privacy-and-security)
- [Reporting a problem](#reporting-a-problem)
- [Contributing](#contributing)
- [Support](#support)
- [Credits](#credits)
- [License](#license)

</details>

## Features

- Lesson calendar with upcoming and cancelled lessons
- Canteen calendar for snacks, lunches, and afternoon snacks
- Assignments calendar for homework deadlines and exams
- Configurable per-subject grade sensors
- Notification sensor covering all available EduPage event types
- Event entity for automation-friendly new grade, homework, message, exam,
  timetable-change, school-arrival, and behaviour-note events
- Read-only homework to-do list with deadlines and completion status
- Summary sensors for open and overdue homework, the next deadline, and
  upcoming exams
- Structured, bounded notification data for dashboards and automations
- Sensors for timetable changes and missing teachers
- Sensor showing the next school-bell time
- First- and second-term grade-average sensors
- Services for choosing, cancelling, and rating meals
- Text assessments and behavior notes supplied by EduPage
- Service for sending EduPage messages
- Multiple students and EduPage accounts through separate config entries
- Modern app-code two-factor authentication
- Interactive reauthentication when a stored session expires
- Czech, English, German, Polish, Slovak, and Spanish translations
- Restoration of the last known sensor states after Home Assistant restarts or temporary EduPage outages
- Privacy-safe diagnostics for troubleshooting account capabilities, partial
  data failures, student filtering, assignments, and grade metadata

## Installation

Version 0.8.0 and later require Home Assistant 2023.11.0 or newer because the
integration provides a native to-do entity.

### HACS

1. Open **HACS** in Home Assistant.
2. Select **Integrations**.
3. Search for **EduPage** or **homeassistantedupage**.
4. Install the integration.
5. Restart Home Assistant when requested.

### Manual installation

1. Download this repository.
2. Copy `custom_components/homeassistantedupage` into the `custom_components` directory of your Home Assistant configuration.
3. Restart Home Assistant.

The resulting directory should look like this:

```text
config/
└── custom_components/
    └── homeassistantedupage/
        ├── __init__.py
        ├── manifest.json
        └── ...
```

## Configuration

The following instructions apply to supported student and parent
accounts. Teacher account support is not yet generally available.

1. Open **Settings → Devices & services** in Home Assistant.
2. Select **Add integration**.
3. Search for **EduPage**.
4. Enter the EduPage username, password, and school subdomain.
5. Complete two-factor authentication if requested.
6. Select the student whose data should be imported.

For a school URL such as `https://example.edupage.org`, enter `example` as the subdomain.

Create a separate config entry for every student you want to expose. This also applies when an account contains multiple students or when several EduPage accounts use the same school domain.

## Authentication and reauthentication

The integration supports EduPage's modern app-code two-factor authentication flow. During normal operation, Home Assistant reuses the stored PHP session and does not request a new two-factor code during every update.

Starting with version 0.4.0, newly configured and reauthenticated entries do not store the EduPage password. They store the username, subdomain, selected student, and PHP session ID required for polling. If the session expires or becomes invalid, Home Assistant starts a reauthentication flow and asks for the password again.

The PHP session ID grants access to the EduPage session and must be treated as sensitive data.

## Entities

The exact entity IDs are assigned by Home Assistant and may differ from the examples in this document.

| Entity | State | Details |
| --- | --- | --- |
| Lesson calendar | Current or next lesson | Timetable and cancelled lessons as calendar events |
| Canteen calendar | Current or next meal | Snack, lunch, and afternoon-snack events |
| Assignments calendar | Current or next assignment | Homework deadlines and exams as all-day events |
| Subject sensor | Number of grades | Grade details in attributes |
| Text assessments sensor | Number of text assessments | Text assessments and available behaviour notes |
| Notification sensor | Number of notifications | Structured events, event counts, and legacy flat attributes |
| Event entity | Timestamp of the latest supported event | New grade, homework, message, exam, timetable-change, arrival, and behaviour-note events |
| Homework to-do list | Number of incomplete homework items | Native read-only to-do items with deadlines and completion status |
| Open-homework sensor | Number of incomplete homework items | Includes dated and undated homework |
| Overdue-homework sensor | Number of overdue homework items | Incomplete homework with a deadline before today |
| Next-homework-deadline sensor | Date of the next deadline | Includes subject, assignment text, and remaining days in attributes |
| Upcoming-exams sensor | Number of upcoming exams | Dated exams scheduled for today or later |
| Timetable-changes sensor | Number of changes today | Changed class, lesson, title, and action |
| Missing-teachers sensor | Number of missing teachers today | Teacher names and person IDs |
| Next-ringing sensor | Next ringing time | Ringing type and time |
| First-term average sensor | Numeric grade average | Grade count and per-subject averages |
| Second-term average sensor | Numeric grade average | Grade count and per-subject averages |

Seeing many entities after setup can be expected because EduPage may return every subject offered by the school, including subjects not taken by the selected student and class-like entries. Open **Settings → Devices & services → EduPage → Configure** to select the subjects for which grade sensors should be created. Other EduPage entities are not affected by this selection.

Existing installations continue to expose all returned subjects until a selection is explicitly saved. Selecting no subjects disables all per-subject grade sensors.

### Entity names

Default entity names use the student's initials to remain compact when several
students are configured. For example, the entities for `Max Example` are named
`[ME] Mathematics`, `[ME] Homework`, and `[ME] Timetable`.

The underlying unique IDs remain unchanged. Existing entity IDs, dashboard
references, automations, and names customized by the user are therefore
preserved when upgrading from an earlier release.

## Calendars

### Lesson calendar

Open **Calendar** in the Home Assistant sidebar to see the imported timetable. The state of a calendar entity normally represents only the event that is active now or comes next. Other lessons remain available in the calendar.

Cancelled lessons are included and marked with a `[Canceled]` prefix.

Example dashboard card:

```yaml
type: calendar
entities:
  - calendar.edupage_example_student
initial_view: listWeek
```

Replace the example entity ID with the calendar entity created on your system.

### Learning content and subject plans (development)

The read-only **Lessons** calendar (Czech: **Probírané učivo**) exposes each
lesson with a teacher-entered topic, from 14 days ago through 7 days ahead.
Its UID depends on the child, date, period and subject, so editing a topic does
not create another event. Descriptions include parent-visible notes, teacher
names and explicit attachment links; attachments are never downloaded.

The **Subject plans** sensor exposes the latest actually taught topics for each
assigned subject, with `last_taught` and `current_basis: latest_taught`. This is
not a prediction of the teacher's progress. Period/chapter labels are retained
when provided by EduPage; absent future dates or periods are not inferred.
The SDK returns the full bounded subject plan; HA state only includes the
current/latest taught topics to keep recorder attributes small.

Plan sources load in the background after setup, then refresh approximately
12-hourly (and when the date changes). Child/class-matched `h_dailyplan` and
`h_clearplany` signals invalidate their respective caches during normal timeline
polls. Batches are coalesced, with at least 2 minutes between successful reads
and a 10-minute retry delay on failure. This does not introduce push delivery
or a new timeline polling loop.

The option **Hide technical h_* notifications** is enabled by default. These
signals still invalidate caches, but are excluded from notification entities.
Actual content changes after the initial successful snapshot fire
`edupage_lesson_plan_updated`, containing `entry_id`, `student_id`,
`student_name`, `subject_id`, `subject`, `date`, and a lesson `uid` or subject
`plan_id`/`topic_id`. An undated subject topic has `date: null`; startup/reload
does not replay old content as new events.

Failures retain the last successful content with `data_stale: true` and
`last_success`. A plan-source error does not discard grades, tasks or other
sources and does not itself request reauthentication. Normal account-session
validation still handles genuine account expiry. Empty published plan lists
are valid empty calendars/sensors; unsupported response shapes remain marked
stale rather than being misreported as a successful empty result.

Limits: a maximum 32-day SDK range, 400 lessons, 40 assigned subject plans,
300 topics per subject and 1,200 topics total; topic/note text is capped at
2,000 characters. HA current-topic attributes have an approximately 10 KB
content budget. Changed/oversized responses fail that source safely.

Successful learning-plan snapshots survive config-entry reloads within the same
HA process, scoped to the same entry/child/account/session. Reload forces a fresh
read; if it fails, the previous content and success time remain with stale=true.
Changing account/session binding or deleting the entry discards that cache. This
is in-memory reload recovery, not persistent storage across Core restarts.
Known SDK parser failures log a fixed reason code and safe explanatory message;
arbitrary exception text and source contents remain excluded from diagnostics.

### Retrieving calendar events in an automation

Use `calendar.get_events` when an automation needs more than the current or next event:

```yaml
action: calendar.get_events
target:
  entity_id: calendar.edupage_example_student
data:
  duration:
    hours: 24
response_variable: school_agenda
```

The response variable can then be processed by template actions, for example to determine the first lesson of the day.

See the [Home Assistant calendar documentation](https://www.home-assistant.io/integrations/calendar/) for details.

### Canteen calendar

The canteen calendar is created even when no menu is currently available. If supported by the school, it contains snack, lunch, and afternoon-snack events for the next 14 days.

A missing or empty menu therefore results in an empty calendar rather than the entity being omitted. Not every school uses the EduPage canteen feature.

### Assignments calendar

The assignments calendar combines homework deadlines and exams returned by
EduPage. Both appear as all-day events on their respective date. Homework that
EduPage reports as completed remains visible and is marked with a `[Completed]`
prefix.

The calendar is created even when no assignment is currently available. Its
contents depend on the notifications returned by EduPage, so older entries may
disappear when EduPage no longer includes their notifications.

Example dashboard card:

```yaml
type: calendar
entities:
  - calendar.edupage_assignments_example_student
initial_view: listWeek
```

The `calendar.get_events` action shown above can also be used with this entity
to retrieve homework deadlines and exams for automations.

## Homework to-do list

The integration creates a native Home Assistant to-do entity for each student,
even when EduPage currently returns no homework. Its state is the number of
incomplete homework items. Each item can include the subject, assignment text,
deadline, completion status, and author.

The entity is read-only because the EduPage API currently exposes homework
notifications but no supported method for changing homework. Its items reflect
the homework notifications available to the integration, so older assignments
may disappear when EduPage no longer returns their notifications.

Use `todo.get_items` to retrieve incomplete homework in an automation:

```yaml
action: todo.get_items
target:
  entity_id: todo.edupage_homework_example_student
data:
  status:
    - needs_action
response_variable: homework
```

Replace the example entity ID with the to-do entity created on your system.

## Assignment summary sensors

Four sensors provide compact states for dashboards and automations:

- **Open homework** counts every incomplete homework notification, including
  assignments without a deadline.
- **Overdue homework** counts incomplete homework with a deadline before today.
- **Next homework deadline** exposes the nearest incomplete deadline from today
  onward. Its attributes include the subject, assignment text, and the number
  of remaining days.
- **Upcoming exams** counts dated exams scheduled for today or later.

All four sensors retain their last known state during a temporary EduPage
notification outage and expose `data_stale: true` while that value is stale.

Example entities card:

```yaml
type: entities
title: School overview
entities:
  - entity: sensor.edupage_open_homework_example_student
    name: Open homework
  - entity: sensor.edupage_overdue_homework_example_student
    name: Overdue homework
  - entity: sensor.edupage_next_homework_deadline_example_student
    name: Next deadline
  - entity: sensor.edupage_upcoming_exams_example_student
    name: Upcoming exams
```

Replace the example entity IDs with the sensors created on your system.

## Grade sensors

By default, the integration creates a sensor for every subject returned by EduPage. The subject selection described above can be used to limit these sensors. Each sensor's state is the number of imported grades for that subject. Grade details are exposed as numbered attributes, for example:

```yaml
student:
  id: 12345
  name: Example Student
grade_1_title: Written test
grade_1_grade_n: 2
grade_1_date: "2026-08-20 08:00:00"
grade_1_teacher: Example Teacher
```

Depending on the information supplied by the school, attributes may also include maximum points, percentages, class averages, and teacher comments.

For convenient access to the most recent grade, each subject sensor also exposes the following attributes:

- `latest_grade`
- `latest_grade_title`
- `latest_grade_date`
- `latest_grade_teacher`
- `latest_grade_comment`
- `latest_grade_percent`
- `latest_grade_max_points`
- `latest_grade_class_avg_grade`

The latest grade is determined by its date rather than by the order returned by EduPage. Optional attributes are omitted when the corresponding information is not provided by the school.

Inspect the sensor under **Developer tools → States** to see its actual entity ID and attributes.

Example template:

```jinja2
{{ state_attr('sensor.edupage_example_student_mathematics',
              'grade_1_grade_n') }}
```

### Term-average sensors

Separate sensors expose the arithmetic average for numeric grades in the first and second terms. Non-numeric grades are ignored when calculating the average. Their attributes include:

- `school_year`
- `term`
- `grade_count`
- `grade_average`
- `subject_averages`

If no numeric grades are available, the sensor reports an unknown value.

### Text assessments

Each student has a **Text assessments** sensor. Its state is the total number
returned by EduPage's text-grade API for the current grading period. It includes
behavior notes when the API supplies them. The `assessments` attribute contains
up to 50 entries, newest dated entry first, with `id`, `text`, `type`, `date`,
`subject_id` and `subject`. Undated entries follow dated entries. `latest` holds
the first exposed entry, or `null` when none can be exposed.
`latest_with_text` holds the newest entry with a non-empty comment, even if it
is outside the exposed list. Whitespace-only comments are ignored for this
attribute. An entry too large to fit the attribute budget is not exposed. Types are the raw
EduPage values; no interpretation as positive/negative behavior is applied.
Subject selection for numeric grade sensors does not hide these assessments.

The attribute list is also limited by size: `assessments_exposed` and
`assessments_truncated` indicate how much is shown. The count covers all returned
entries. A failed optional fetch retains the last known count and attributes,
with `data_stale: true`. Without a previous value the sensor is unavailable.
API 0.13.0 may fail for accounts with no text-grade collection and skips entries
without a subject ID; such data cannot currently be exposed by this integration.
Diagnostics include only fetch status and count, never assessment contents.

Existing subject sensors also expose matching entries under `text_assessments`,
with `text_assessments_count`, `text_assessments_exposed`,
`text_assessments_truncated`, `text_assessments_latest` and
`text_assessments_latest_with_text`. These attributes do not affect the numeric
grade count or average. Their independent freshness is indicated by
`text_assessments_data_stale`; cached text assessments survive temporary fetch
failures and restarts. The overview remains available independently of which
subject sensors are selected.

Example Markdown dashboard card (replace the entity ID with yours):

```yaml
type: markdown
title: Latest text assessment
content: >-
  {% set latest = state_attr('sensor.edupage_text_assessments_student', 'latest_with_text') %}
  {% if latest %}
  **{{ latest.subject or 'General' }}** — {{ latest.date or 'No date' }}

  {{ latest.text or 'No text' }}
  {% else %}
  No text assessment available.
  {% endif %}
```

## Notifications

The notification sensor counts all notification types returned by EduPage. Its `events` attribute contains the newest events that safely fit within Home Assistant's recorder attribute-size limit, with an additional hard limit of 50 events.

```yaml
id: 123456
type: homework
text: Complete exercises 1–5
timestamp: "2026-09-03 10:30:00"
deadline: "2026-09-05"
subject: Mathematics
author: Example Teacher
```

The `type_counts` attribute contains the number of events grouped by type.

The `event_count` attribute always contains the total number of notifications returned by EduPage. `events_exposed` reports how many event details are included in the sensor attributes, while `events_truncated` indicates that additional events were omitted to remain below Home Assistant's recorder limit.

For backward compatibility, the integration also exposes the same included events as flat attributes such as `event_1_text`, `event_1_deadline`, and `event_1_subject`. The structured and flat representations are reduced together so they always refer to the same set of events.

Example Markdown card:

```yaml
type: markdown
title: Latest EduPage notification
content: >-
  {% set entity = 'sensor.edupage_notification_example_student' %}
  {% set events = state_attr(entity, 'events') or [] %}
  {% if events %}
    **{{ events[0].subject or events[0].type }}**

    {{ events[0].text }}

    Deadline: {{ events[0].deadline or 'not provided' }}
  {% else %}
    No notifications available.
  {% endif %}
```

### Using EduPage events in automations

The event entity changes state whenever a new supported EduPage timeline item
is received after the integration has started. Existing notifications form the
initial baseline and are not replayed during setup or after a Home Assistant
restart.

The same event types are available as device triggers in Home Assistant's
visual automation editor. Select the EduPage device for the student and then
choose the required trigger, such as **A new grade was received** or **New
homework was received**. Trigger data contains the same structured attributes
as the event entity.

Supported Home Assistant event types are:

- `new_grade`
- `new_homework`
- `new_message`
- `new_exam`
- `timetable_change`
- `arrival_at_school`
- `new_note` (behaviour note: praise or reprimand, EduPage "Včielka")

Example automation trigger:

```yaml
triggers:
  - trigger: state
    entity_id: event.edupage_events_example_student
conditions:
  - condition: template
    value_template: "{{ trigger.to.attributes.event_type == 'new_homework' }}"
actions:
  - action: notify.notify
    data:
      title: New homework
      message: >-
        {{ trigger.to.attributes.subject or 'EduPage' }}:
        {{ trigger.to.attributes.text }}
```

Depending on the event, attributes can include the EduPage event ID, student,
subject, author, timestamp, deadline, completion state, starred state, and raw
additional event data. An arrival event only represents a recorded arrival; it
is not a reliable continuous presence state.

New-grade events additionally expose structured grade information when it is
available, including the grade, percentage, maximum points, class average,
title, comment, and teacher. EduPage uses different identifiers for timeline
events and grades; the integration resolves both direct and nested references
before attaching these attributes.

Behaviour notes (EduPage timeline type `vcelicka`, praise and reprimands) carry
no free text. New-note events and the notification sensor expose the note
category as `note_label` (for example *Nerešpektuje pokyny učiteľa*) and the
raw category code as `note_type`; `text` falls back to the label. In the
notification sensor both fields are also available as legacy flat attributes
(`event_N_note_label`, `event_N_note_type`) and are omitted when EduPage does
not provide them.

Because a behaviour note is personal and a parent account shares one timeline
across siblings, a `new_note` event is only emitted when the note can be
reliably attributed to the student: the recipient must match the student by
person ID or by full name (ignoring case and accents). Notes with a missing,
school-wide, class, group, or otherwise ambiguous recipient are not emitted.
The notification sensor still lists every timeline item, unchanged.

There is currently no dedicated EduPage dashboard card. Home Assistant's standard calendar, entity, Markdown, and template cards can be used instead.

## Substitution and ringing sensors

The timetable-changes sensor exposes changes reported for the current day. Its state is the number of changes, with details stored in `change_N_*` attributes.

The missing-teachers sensor reports the number of missing teachers for the current day and exposes their names and person IDs as attributes.

The next-ringing sensor shows the next available school-bell time and whether it announces a lesson or a break.

These entities may remain empty or unavailable when the school does not publish the corresponding data through EduPage.

## Services

The integration registers the following services under the `homeassistantedupage` domain:

| Service | Purpose |
| --- | --- |
| `homeassistantedupage.choose_meal` | Choose a menu for a particular date and meal type |
| `homeassistantedupage.sign_off_meal` | Cancel the selected meal |
| `homeassistantedupage.rate_meal` | Rate a meal's quantity and quality |
| `homeassistantedupage.send_message` | Send a message to students or teachers |

The services appear as actions in Home Assistant's automation and script editors.

### Choose a meal

```yaml
action: homeassistantedupage.choose_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

Supported meal types are `snack`, `lunch`, and `afternoon_snack`. Menu numbers range from 1 to 8.

### Sign off a meal

```yaml
action: homeassistantedupage.sign_off_meal
data:
  date: "2026-09-04"
  meal_type: lunch
```

### Rate a meal

```yaml
action: homeassistantedupage.rate_meal
data:
  date: "2026-09-04"
  meal_type: lunch
  menu_number: "2"
  quantity: 8
  quality: 9
```

Both ratings use a scale from 1 to 10. Rating is only possible when EduPage provides a rating object for that menu.

### Send a message

```yaml
action: homeassistantedupage.send_message
data:
  recipients:
    - "12345"
    - "Example Teacher"
  body: "Please bring your homework tomorrow."
```

Recipients can be specified using a numeric EduPage person ID or an exact name, matched case-insensitively. Unknown recipients cause the service call to fail rather than sending the message to an unintended person.

### Selecting an account for a service

When only one EduPage config entry is loaded, `entry_id` can be omitted. When several entries are loaded, every service call must specify the target config entry:

```yaml
action: homeassistantedupage.choose_meal
data:
  entry_id: "01J4EXAMPLEENTRYID"
  date: "2026-09-04"
  meal_type: lunch
  number: 2
```

An unknown `entry_id` is rejected. This prevents a meal or message action from accidentally being executed for another account.

## Update interval

EduPage data is fetched from the cloud approximately every 30 minutes. Timetable and canteen data are requested for the next 14 days. Changes are therefore not necessarily visible immediately.

### Temporary outages and stale data

If EduPage or one of its data endpoints is temporarily unavailable, the
integration does not replace the last successful coordinator data with an empty
result. Grade, notification, assignment-summary, substitution, ringing, and
term-average sensors retain their last known value where possible and expose
`data_stale: true` until their data source refreshes successfully again.

This prevents a connection problem from appearing as a real value of zero.
Home Assistant still records the failed coordinator update, so the outage
remains visible in the integration status and diagnostics.

## Troubleshooting

### No entities appear

- Restart Home Assistant after installing or updating the integration.
- Check **Settings → System → Logs** for messages containing `homeassistantedupage`.
- Confirm that the username, password, and school subdomain are correct.
- Verify that the selected account can access student data in EduPage.

### Two-factor authentication fails

- Use the current app code shown by EduPage.
- Ensure that Home Assistant can reach the school's EduPage instance.
- Start the configuration again if the challenge has expired.

### Home Assistant requests reauthentication

The stored EduPage session has expired or become invalid. Enter the password again and complete two-factor authentication if requested. The new password is used to obtain a session and is not stored in the config entry.

### Only the next calendar event is visible

This is normal Home Assistant calendar behavior. Open the Calendar panel, use a calendar card, or call `calendar.get_events` to retrieve all events for a period.

### A subject sensor has no grade attributes

The school may expose the subject without publishing grades for it. The sensor will report that no grades are available yet.

### A canteen or substitution entity is empty

The school may not use that EduPage feature, the account may not have permission to access it, or no relevant data may currently be available.

### Downloading diagnostics

Open **Settings → Devices & services → EduPage**, select the relevant config
entry, open its menu, and choose **Download diagnostics**. The report contains
only allowlisted technical information such as runtime health, per-section
refresh status and counts, exception class names, event types, student-filter
statistics, grade field coverage, anonymized data paths, and grade-event linkage
statistics. It does not contain account credentials, school or student
identifiers, names, grades, assignment text, messages, timetable details, or
meal descriptions. Exception messages and raw EduPage payloads are not
included.

Attach the diagnostics file to a bug report when data is missing, student
filtering behaves unexpectedly, or a feature works for one school but not
another.

## Privacy and security

- Protect the Home Assistant configuration directory and its backups.
- Treat the stored PHP session ID like a password.
- Do not publish usernames, passwords, session IDs, student names, grades, timetable details, or message contents.
- Sanitize debug logs before attaching them to a public issue. Debug logs may contain personal school data.
- Integration diagnostics are deliberately allowlisted and contain aggregate
  capability information only. Review any file before sharing it publicly.

Version 0.4.0 and later do not persist the password for newly configured or reauthenticated entries. Entries created by older releases may still contain a previously stored password until they are reauthenticated or recreated.

## Reporting a problem

Before opening an issue:

1. Update the integration to the latest release.
2. Restart Home Assistant.
3. Check the Home Assistant logs.
4. Search the [existing issues](https://github.com/rine77/homeassistantedupage/issues).
5. Download the privacy-safe diagnostics for the affected config entry.

When creating an issue, include:

- the integration version;
- the Home Assistant version;
- the EduPage account type (student, parent, or teacher);
- a concise description of the expected and actual behavior;
- relevant, sanitized log messages;
- whether the account uses two-factor authentication;
- which EduPage features are enabled by the school.

Never post credentials, PHP session IDs, or personally identifiable school data.

## Contributing

This project benefits from users across different countries,
schools and EduPage account types.

You do not need to be a developer to contribute.

We welcome:

- Real-world use cases and feature suggestions
- Testing of development versions
- Bug reports and privacy-safe diagnostics
- Documentation improvements
- Translations
- Code contributions and regression tests

We are particularly interested in feedback from teachers and users
with different EduPage account configurations.

Please use GitHub Discussions for ideas and general feedback, and
GitHub Issues for reproducible bugs and concrete feature requests.

Keep pull requests focused on one topic and include tests for
behavior changes where possible.

- [Roadmap](https://github.com/rine77/homeassistantedupage/discussions/172)
- [Discussions](https://github.com/rine77/homeassistantedupage/discussions)
- [Issues](https://github.com/rine77/homeassistantedupage/issues)
- [Pull requests](https://github.com/rine77/homeassistantedupage/pulls)

## Support

If you find this integration useful and would like to support its development:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-yellow?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/rine77)

## Credits

Thanks to everyone who has contributed code, testing, translations, reports, and feedback, and to the maintainers of [edupage-api](https://github.com/EdupageAPI/edupage-api).

## License

See the repository's [license file](LICENSE) for details.
