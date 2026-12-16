"""One authoritative per-date policy for review, UI, and direct export."""

from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime

from .models import ClassConfig, DateAssessment, DateEvidence, Decision, Resolution, Response, ReviewRow, Template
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


def analyze_responses(template: Template, responses, resolutions: tuple[Resolution, ...] = ()):
    """Rebuild associations from original records and validated session decisions."""
    known = {student.student_id for student in template.students}
    actions = {action.row: action for action in resolutions}
    if len(actions) != len(resolutions):
        raise ValueError("Duplicate resolution for a Forms row.")
    received, invalid, excluded = defaultdict(list), defaultdict(list), defaultdict(list)
    indexed, unmatched = defaultdict(list), []
    unknown = Counter()
    for original in responses:
        response = original
        action = actions.pop(original.row, None)
        possible = original.possible_days if original.started else template.dates
        if action:
            if not action.changed_at or (not action.student_id and not action.reason.strip()):
                raise ValueError("An exclusion needs a reason and all decisions need a timestamp.")
            if not action.student_id:
                for day in possible:
                    excluded[day].append(original)
                continue
            response = replace(original, student_id=action.student_id, issue="", warnings=())
            if action.student_id not in known or response.day not in template.dates or response_issue(response):
                raise ValueError("Match to an enrolled student only when both timestamps are valid for a template date.")
        if response_issue(response):
            unmatched.append(original)
            for day in possible:
                invalid[day].append(response)
        elif response.day not in template.dates or response.student_id not in known:
            unmatched.append(original)
            unknown[response.day] += 1
        else:
            indexed[response.student_id, response.day].append(response)
        received[response.day].append(response)
    if actions:
        raise ValueError("Resolution refers to a missing Forms row.")

    result = {}
    for day in template.dates:
        records = received[day]
        years = {r.started.year for r in records if r.started}
        issues = []
        if len(years) > 1:
            issues.append("The same day/month occurs in multiple years. Split the Forms export by year.")
        if day in template.years and years - {template.years[day]}:
            issues.append("Response year does not match the explicit template year.")
        year_issue = bool(issues)
        matched = {sid for sid in known if (sid, day) in indexed}
        pending = set()
        # A self-declared number alone cannot rule out another unmatched student.
        if any(not r.student_id for r in invalid[day] + excluded[day]):
            pending.update(known - matched)
        for r in invalid[day]:
            pending.update({r.student_id, r.declared_id, r.unverified_id} & known)
        for r in excluded[day]:
            pending.update(({r.student_id, r.declared_id, r.unverified_id} & known) - matched)
        if invalid[day]:
            issues.append(f"Resolve {len(invalid[day])} problematic response(s) before exporting.")
        if excluded[day] and pending:
            issues.append("Review possible absences after exclusion. Choose Review manually.")
        if not records and not invalid[day]:
            state = "NO_RESPONSES"
        elif invalid[day] and not matched and not unknown[day]:
            state = "NO_VALID_RESPONSES"
        elif issues:
            state = "REVIEW_REQUIRED"
        elif not matched:
            state = "NO_MATCHES"
        else:
            state = "VALID"
        existing = sum(has_existing_record(*template.existing[sid, day]) for sid in known)
        duplicates = sum(len(indexed[sid, day]) - 1 for sid in matched)
        latest = max((r.started for r in records + excluded[day] if r.day == day and r.started and not r.started.tzinfo), default=None)
        result[day] = DateEvidence(day, len(known), len(records) + sum(r.day == day for r in excluded[day]),
                                   len(matched), unknown[day], duplicates, len(invalid[day]), existing,
                                   state, tuple(issues), frozenset(pending), year_issue, latest, len(excluded[day]))
    return result, indexed, unmatched


def date_evidence(template: Template, responses) -> dict[str, DateEvidence]:
    return analyze_responses(template, responses)[0]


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
    context = rows[0].analysis if rows else None
    evidence_by_day, indexed, _ = analyze_responses(template, context.responses if context else (),
                                                     context.resolutions if context else ())
    by_day = {day: [row for row in rows if row.day == day] for day in template.dates}
    for day, selected in by_day.items():
        errors = []
        expected_keys = {(student.student_id, day) for student in template.students}
        if {row.key for row in selected} != expected_keys or len(selected) != len(expected_keys):
            errors.append("The review must contain exactly one record per template student.")
        if context is None or any(row.analysis != context for row in selected):
            errors.append("Missing or inconsistent analysis provenance; reanalyze the workbooks.")
        evidence = evidence_by_day[day]
        expected_config = dict(context.configs).get(day) if context else None
        if context and context.template_hash != template.sha256:
            errors.append("The review belongs to another template.")
        if context and dict(context.template_years) != template.years:
            errors.append("Template year metadata changed after analysis.")
        manual_mode = bool(selected) and all(row.manual_review for row in selected)
        if len({row.manual_review for row in selected}) > 1:
            errors.append("Manual review authorization must apply to the whole date.")
        if evidence.invalid_responses:
            errors.extend(evidence.issues)
        if not evidence.automatic_allowed and not manual_mode:
            errors.append(f"{evidence.base_state}: choose Review manually or resolve pending responses before exporting this date.")
            errors.extend(evidence.issues)
        roster = {student.student_id: student for student in template.students}
        for row in selected:
            if row.student != roster.get(row.student.student_id) or not raw_equal(row.existing, template.existing.get(row.key)):
                errors.append("Student coordinates or existing values do not match the template.")
            if row.config != expected_config or (current_configs is not None and row.config != current_configs.get(day)):
                errors.append("Class settings changed after analysis; reanalyze before exporting.")
            expected_responses = indexed.get(row.key, [])
            allowed = evidence.can_calculate(row.student.student_id)
            if row.responses != expected_responses:
                errors.append("Recorded responses differ from the analysis inputs.")
            automatic = calculate(expected_responses[-1].completed if expected_responses else None, row.config) if allowed else None
            if row.automatic != automatic:
                errors.append("The automatic result is inconsistent with the analyzed class settings.")
            if row.final is None:
                continue
            try:
                row.final.validate(row.config.duration)
            except ValueError as error:
                errors.append(str(error))
            if row.source == "Automatic":
                if not allowed or row.final != automatic or (row.replacing_existing and not row.changed_at):
                    errors.append("Automatic decisions are disabled or inconsistent for this date.")
            elif row.source == "Existing":
                if row.final != existing_decision(row):
                    errors.append("The preserved decision differs from the official existing record.")
            elif row.source in {"Manual", "Selected response"}:
                if not row.changed_at or (not allowed and not manual_mode):
                    errors.append("A manual decision needs explicit authorization for this date.")
                if row.source == "Selected response":
                    if evidence.year_issue:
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
        result[day] = DateAssessment(evidence, state, sum(bool(row.changed_at) for row in selected),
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
