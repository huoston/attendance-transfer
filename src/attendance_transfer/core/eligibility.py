"""One authoritative per-date policy for review, UI, and direct export."""

from collections import Counter
from datetime import datetime

from .models import ClassConfig, DateAssessment, DateEvidence, Decision, Response, ReviewRow, Template
from .minutes import has_existing_record, normalize_minutes, raw_equal


def response_issue(response: Response) -> str:
    if response.issue:
        return response.issue
    if not isinstance(response.started, datetime) or not isinstance(response.completed, datetime):
        return "Missing or invalid timestamp"
    if response.started.tzinfo is not None or response.completed.tzinfo is not None:
        return "Timezone-aware timestamp requires review"
    if response.started.date() != response.completed.date() or response.completed < response.started:
        return "Start/completion dates differ or timestamps are reversed"
    if not isinstance(response.student_id, str) or not response.student_id.isascii() or not response.student_id.isdigit():
        return "Invalid institutional student ID"
    return ""


def date_evidence(template: Template, responses: list[Response] | tuple[Response, ...]) -> dict[str, DateEvidence]:
    if any(not isinstance(response.started, datetime) or response.started.tzinfo is not None for response in responses):
        raise ValueError("A response has no reliable local Start time; its class date cannot be inferred.")
    known = {student.student_id for student in template.students}
    result = {}
    for day in template.dates:
        received = [response for response in responses if response.day == day or
                    (response_issue(response) and isinstance(response.completed, datetime) and
                     f"{response.completed.day}/{response.completed.month}" == day)]
        years = {response.started.year for response in received}
        issues = []
        if len(years) > 1:
            issues.append("The same day/month occurs in multiple years; split the Forms export by year.")
        if day in template.years and any(year != template.years[day] for year in years):
            issues.append("Response year does not match the explicit template year.")
        invalid = [response for response in received if response_issue(response)]
        valid = [response for response in received if not response_issue(response)]
        matched = {response.student_id for response in valid if response.student_id in known}
        unknown = sum(response.student_id not in known for response in valid)
        counts = Counter(response.student_id for response in valid)
        duplicates = sum(count - 1 for count in counts.values())
        if invalid:
            issues.append(f"{len(invalid)} invalid responses require manual review; no automatic absences are inferred.")
        if not received:
            state = "NO_RESPONSES"
        elif not valid:
            state = "NO_VALID_RESPONSES"
        elif issues:
            state = "REVIEW_REQUIRED"
        elif not matched:
            state = "NO_MATCHES"
        else:
            state = "VALID"
        existing = sum(has_existing_record(code, minutes)
                       for (student_id, date), (code, minutes) in template.existing.items() if date == day)
        result[day] = DateEvidence(day, len(known), len(received), len(matched), unknown, duplicates, len(invalid), existing, state, tuple(issues))
    return result


def existing_decision(row: ReviewRow) -> Decision | None:
    code, minutes = row.existing
    try:
        parsed = normalize_minutes(minutes)
        if code not in {"Y", "N"} or not parsed.valid:
            return None
        decision = Decision("Absent" if code == "N" else "Present", parsed.value)
        decision.validate(row.config.duration)
        return decision
    except (ValueError, TypeError, OverflowError):
        return None


def assess_dates(template: Template, rows: list[ReviewRow], current_configs: dict[str, ClassConfig] | None = None) -> dict[str, DateAssessment]:
    # Import locally to keep the pure calculation independent of policy helpers.
    from .attendance import calculate
    result = {}
    by_day = {day: [row for row in rows if row.day == day] for day in template.dates}
    for day, selected in by_day.items():
        errors = []
        context = selected[0].analysis if selected else None
        expected_keys = {(student.student_id, day) for student in template.students}
        if {row.key for row in selected} != expected_keys or len(selected) != len(expected_keys):
            errors.append("The review must contain exactly one record per template student.")
        if context is None or any(row.analysis != context for row in selected):
            errors.append("Missing or inconsistent analysis provenance; reanalyze the workbooks.")
        evidence = date_evidence(template, context.responses if context else [])[day]
        expected_config = dict(context.configs).get(day) if context else None
        if context and context.template_hash != template.sha256:
            errors.append("The review belongs to another template.")
        if context and dict(context.template_years) != template.years:
            errors.append("Template year metadata changed after analysis.")
        manual_mode = bool(selected) and all(row.manual_review for row in selected)
        if len({row.manual_review for row in selected}) > 1:
            errors.append("Manual review authorization must apply to the whole date.")
        if not evidence.automatic_allowed and not manual_mode:
            errors.append(f"{evidence.base_state}: automatic attendance is disabled; choose Review manually before exporting this date.")
            errors.extend(evidence.issues)
        roster = {student.student_id: student for student in template.students}
        for row in selected:
            if row.student != roster.get(row.student.student_id) or not raw_equal(row.existing, template.existing.get(row.key)):
                errors.append("Student coordinates or existing values do not match the template.")
            if row.config != expected_config or (current_configs is not None and row.config != current_configs.get(day)):
                errors.append("Class settings changed after analysis; reanalyze before exporting.")
            expected_responses = [response for response in (context.responses if context else [])
                                  if response.day == day and response.student_id == row.student.student_id and not response_issue(response)]
            if row.responses != expected_responses:
                errors.append("Recorded responses differ from the analysis inputs.")
            automatic = calculate(expected_responses[-1].completed if expected_responses else None, row.config) if evidence.automatic_allowed else None
            if row.automatic != automatic:
                errors.append("The automatic result is inconsistent with the analyzed class settings.")
            if row.final is None:
                continue
            try:
                row.final.validate(row.config.duration)
            except ValueError as error:
                errors.append(str(error))
            if row.source == "Automatic":
                if not evidence.automatic_allowed or row.final != automatic:
                    errors.append("Automatic decisions are disabled or inconsistent for this date.")
            elif row.source == "Existing":
                if row.final != existing_decision(row):
                    errors.append("The preserved decision differs from the official existing record.")
            elif row.source in {"Manual", "Selected response"}:
                if not row.changed_at or (not evidence.automatic_allowed and not manual_mode):
                    errors.append("A manual decision needs explicit authorization for this date.")
                if row.source == "Selected response":
                    years = {response.started.year for response in context.responses if response.day == day}
                    if len(years) > 1 or (day in template.years and years != {template.years[day]}):
                        errors.append("Recorded response years are ambiguous or do not match the template.")
                    if not expected_responses or not -len(expected_responses) <= row.selected_response < len(expected_responses):
                        errors.append("The selected response is invalid.")
                    elif row.final != calculate(expected_responses[row.selected_response].completed, row.config):
                        errors.append("The selected-response result is stale; select the response again.")
            else:
                errors.append("Unknown decision source; choose a valid final attendance decision.")
        undecided = sum(row.final is None for row in selected)
        if undecided:
            errors.append(f"Resolve {undecided} undecided or unknown existing records before exporting.")
        eligible = not errors
        state = "MANUALLY_CONFIRMED" if manual_mode and eligible else ("REVIEW_REQUIRED" if manual_mode or (evidence.automatic_allowed and not eligible) else evidence.base_state)
        if evidence.automatic_allowed and eligible:
            state = "VALID"
        result[day] = DateAssessment(evidence, state, sum(row.manual for row in selected),
            sum(bool(row.source == "Automatic" and row.final and row.final.status == "Absent" and not row.responses) for row in selected),
            undecided, eligible, tuple(dict.fromkeys(errors)))
    return result


def require_exportable(template: Template, rows: list[ReviewRow], days: set[str], current_configs: dict[str, ClassConfig] | None = None) -> dict[str, DateAssessment]:
    if not days or not days <= template.dates.keys():
        raise ValueError("Select at least one valid template date.")
    assessments = assess_dates(template, rows, current_configs)
    errors = [f"{day}: {' '.join(assessments[day].errors)}" for day in template.dates if day in days and not assessments[day].eligible]
    if errors:
        raise ValueError("Export blocked. No dates were exported.\n" + "\n".join(errors))
    return assessments
